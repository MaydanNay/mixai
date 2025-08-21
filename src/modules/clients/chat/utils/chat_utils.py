import os
import re
import uuid
import json
import logging
import asyncio
import mimetypes
from PIL import Image
from io import BytesIO
from unidecode import unidecode
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.responses import FileResponse, RedirectResponse
from fastapi import HTTPException, Response, UploadFile, File
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn

SUBDIRS = {
    "image": "images",
    "audio": "audio",
    "video": "videos",
    "file": "files"
}

# Жёсткая мапа для офис‑форматов
EXT_TO_MIME = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".doc": "application/msword",
    ".xls": "application/vnd.ms-excel",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".default": "application/octet-stream"
}

IMAGE_EXTS = {"jpg", "jpeg", "png", "gif", "webp", "bmp", "heic"}
VIDEO_EXTS = {"mp4", "mov", "3gp", "webm", "mkv"}
AUDIO_EXTS = {"mp3", "wav", "ogg", "m4a", "aac", "amr", "opus"}

# Функция очистки имени файла
def sanitize_filename(filename: str) -> str:
    filename = unidecode(filename)
    filename = re.sub(r'[^\w\.-]', '_', filename)
    return filename[:50]


def sanitize_payload_field(field):
    if field is None:
        return None
    if isinstance(field, (list, dict)) and len(field) == 0:
        return None
    if isinstance(field, str) and not field.strip():
        return None
    try:
        parsed = json.loads(field) if isinstance(field, str) else field
        if isinstance(parsed, (list, dict)) and len(parsed) == 0:
            return None
    except Exception:
        pass
    return field


def _guess_type_from_ext(url_or_name: str) -> str:
    if not url_or_name:
        return "file"
    ext = (url_or_name.split('?')[0].split('.')[-1] or "").lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    return "file"


def _basename_without_uuid(stored_filename: str) -> str:
    try:
        raw = stored_filename.split('?')[0]
        parts = raw.split('_', 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{8,}", parts[0]):
            return parts[1]
        return raw
    except Exception:
        return stored_filename
    

def normalize_attachments(raw_atts):
    """Универсальная нормализация attachments -> список dict {type, url, name}
    Принимает строки, dict{type,url,name}, dict{payload:{url}}
    """
    atts = []
    for att in raw_atts or []:
        try:
            # строка - URL
            if isinstance(att, str):
                url = att
                name = _basename_without_uuid(os.path.basename(url))
                atts.append({"type": _guess_type_from_ext(url), "url": url, "name": name})
                continue

            # dict с payload.url (старый формат)
            if isinstance(att, dict) and isinstance(att.get("payload"), dict) and att["payload"].get("url"):
                url = att["payload"]["url"]
                typ = att.get("type") or _guess_type_from_ext(url)
                name = att.get("name") or att["payload"].get("name") or _basename_without_uuid(os.path.basename(url))
                atts.append({"type": typ, "url": url, "name": name})
                continue

            # dict с url (включая {'url':..., 'name':...})
            if isinstance(att, dict) and att.get("url"):
                url = att.get("url")
                typ = att.get("type") or _guess_type_from_ext(url)
                name = att.get("name") or _basename_without_uuid(os.path.basename(url))
                atts.append({"type": typ, "url": url, "name": name})
                continue

            # неизвестный формат - логируем как предупреждение (но не ломаем)
            logging.warning("Unknown attachment format in history (skipped): %r", att)
        except Exception as e:
            logging.exception("Error normalizing attachment %r: %s", att, e)

    return atts


def _normalize_raw_message(raw):
    """Преобразует raw (None | str | bytes | dict | list/tuple) -> dict:
    { "content": str, "attachments": list }
    """
    if raw is None:
        return {"content": "", "attachments": []}

    # если это строка - попробуем парсить как JSON, иначе возьмём как текст
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except Exception:
            return {"content": raw, "attachments": []}
        raw = parsed

    # bytes -> декодируем и рекурсивно
    if isinstance(raw, (bytes, bytearray)):
        try:
            return _normalize_raw_message(raw.decode("utf-8"))
        except Exception:
            return {"content": str(raw), "attachments": []}

    # dict -> извлекаем поля
    if isinstance(raw, dict):
        content = raw.get("content") or raw.get("message") or raw.get("text") or ""
        atts = raw.get("attachments") or []
        if not atts and isinstance(raw.get("payload"), dict):
            atts = raw["payload"].get("attachments") or raw["payload"].get("urls") or []
        return {"content": content, "attachments": atts}

    # list/tuple -> ищем dict внутри или приводим к строке
    if isinstance(raw, (list, tuple)):
        for item in raw:
            if isinstance(item, dict):
                return _normalize_raw_message(item)
        if len(raw) >= 2 and isinstance(raw[0], str):
            return {"content": str(raw[1]), "attachments": []}
        return {"content": " ".join(map(str, raw)), "attachments": []}

    return {"content": str(raw), "attachments": []}
