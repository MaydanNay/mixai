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

# Функция очистки имени файла
def sanitize_filename(filename: str) -> str:
    filename = unidecode(filename)
    filename = re.sub(r'[^\w\.-]', '_', filename)
    return filename[:50]

def normalize_attachments(raw_atts):
    atts = []
    for att in raw_atts or []:
        # старый формат из Instagram / AI API
        if isinstance(att, dict) and "type" in att and isinstance(att.get("payload"), dict) and "url" in att["payload"]:
            atts.append({"type": att["type"], "url": att["payload"]["url"]})

        # новый формат из вашего WebSocket: { type, url }
        elif isinstance(att, dict) and "type" in att and "url" in att:
            atts.append({"type": att["type"], "url": att["url"]})

        # чистый URL-строка
        elif isinstance(att, str):
            ext = att.rsplit(".", 1)[-1].lower()
            mime = "image" if ext in ("jpg","jpeg","png","gif") else "file"
            atts.append({"type": mime, "url": att})

        else:
            logging.warning(f"Unknown attachment format in history: {att!r}")

    return atts

def _normalize_raw_message(raw):
    """Преобразует raw (None | str | bytes | dict | list/tuple) -> dict:
    { "content": str, "attachments": list }
    """
    if raw is None:
        return {"content": "", "attachments": []}

    # если это строка — попробуем парсить как JSON, иначе возьмём как текст
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except Exception:
            return {"content": raw, "attachments": []}
        raw = parsed  # продолжаем обработку ниже

    # bytes -> декодируем и рекурсивно
    if isinstance(raw, (bytes, bytearray)):
        try:
            return _normalize_raw_message(raw.decode("utf-8"))
        except Exception:
            return {"content": str(raw), "attachments": []}

    # dict -> извлекаем поля
    if isinstance(raw, dict):
        content = raw.get("content") or raw.get("message") or raw.get("text") or ""
        # attachments может быть в разных формах
        atts = raw.get("attachments") or []
        # старый формат с payload
        if not atts and isinstance(raw.get("payload"), dict):
            atts = raw["payload"].get("attachments") or raw["payload"].get("urls") or []
        return {"content": content, "attachments": atts}

    # list/tuple -> ищем dict внутри или приводим к строке
    if isinstance(raw, (list, tuple)):
        # если внутри есть dict — используем его
        for item in raw:
            if isinstance(item, dict):
                return _normalize_raw_message(item)
        # если нет dict — возможно формат ["role","text"] или просто список строк
        if len(raw) >= 2 and isinstance(raw[0], str):
            return {"content": str(raw[1]), "attachments": []}
        return {"content": " ".join(map(str, raw)), "attachments": []}

    # fallback
    return {"content": str(raw), "attachments": []}
