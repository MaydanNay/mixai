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
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.auth.waba.waba_send_message import send_whatsapp_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_users.utils.user_verification import get_current_user

SUBDIRS = {
    "image": "images",
    "audio": "audio",
    "video": "video",
    "file": "documents"
}

# Жёсткая мапа для офис‑форматов
EXT_TO_MIME = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".doc": "application/msword",
    ".xls": "application/vnd.ms-excel",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

# Функция очистки имени файла (адаптация из download_images_crm.py)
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