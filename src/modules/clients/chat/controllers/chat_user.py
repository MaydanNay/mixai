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

# --- НАСТРОЙКА ПАПОК ПРИ СТАРТЕ ---
BASE_UPLOAD = ".uploads/business/chats"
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

# создаём все возможные папки раз и навсегда
for d in SUBDIRS.values():
    os.makedirs(os.path.join(BASE_UPLOAD, d), exist_ok=True)

# Функция очистки имени файла (адаптация из download_images_crm.py)
def sanitize_filename(filename: str) -> str:
    filename = unidecode(filename)
    filename = re.sub(r'[^\w\.-]', '_', filename)
    return filename[:50]

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)

async def a(user_id):
    contacts = await db_conn.execute_query('''
        SELECT ct.contact_id, ct.contact_name, ct.contact_avatar, ct.service, lm.role, lm.message, lm.created_at
        FROM chats.contacts ct
        LEFT JOIN LATERAL (
            SELECT role, message, created_at
            FROM (
                SELECT 'contact' as role, contact_message as message, created_at
                FROM chats.contact_messages ctm
                WHERE ctm.contact_id = ct.contact_id AND ctm.contact_message IS NOT NULL
                UNION ALL
                                            
                SELECT 'user' as role, user_response as message, created_at
                FROM chats.contact_messages ctm
                WHERE ctm.contact_id = ct.contact_id AND ctm.user_response IS NOT NULL
            ) all_messages
            ORDER BY created_at DESC
            LIMIT 1
        ) lm ON TRUE
        WHERE ct.user_id = $1
        ORDER BY lm.created_at DESC
    ''', params=(user_id,), fetch=True)
    
    ready = []
    for contact in contacts:
        if contact["message"]:
            try:
                msg = json.loads(contact["message"])
            except json.JSONDecodeError:
                msg = {"content": contact["message"]}
        else:
            msg = {"content": ""}

        text = msg.get("content", "") or ""

        # Нормализуем вложения к единому виду [{type, url}, …]
        raw_atts = msg.get("attachments", []) or []
        normalized_atts = normalize_attachments(raw_atts)

        # Формируем превью сообщения
        if normalized_atts:
            first_url = normalized_atts[0]["url"]
            ext = first_url.rsplit(".", 1)[-1].lower()
            preview = "Изображение" if ext in ("jpg", "jpeg", "png", "gif", "gif") else "Файл"
        elif text.strip():
            preview = text
        else:
            preview = "Нет сообщений"

        last_time = contact["created_at"].isoformat() if contact["created_at"] else ""

        # Определяем статус "непрочитано" — если последнее сообщение от клиента
        unread = contact["role"] == "contact"

        ready.append({
            "service": contact["service"],
            "customer_id": str(contact["contact_id"]),
            "customer_name": contact["contact_name"],
            "customer_avatar": contact["contact_avatar"] or "/chat/images/defaultavatar.png",
            "last_message": preview,
            "last_time": last_time,
            "unread": unread
        })
    return ready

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

async def insert_contacts(
    user_id: str, contact_id: str, user_response: dict
) -> None:
    try:
        await db_conn.execute_query('''
            INSERT INTO chats.contacts(
                user_id, contact_id, user_response)
            VALUES 
                ($1, $2, $3::jsonb)
            ON CONFLICT (user_id, contact_id) DO UPDATE
            SET user_response = EXCLUDED.user_response,
                updated_at = CURRENT_TIMESTAMP
        ''', params=(user_id, contact_id, user_response))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")


def chat_user(mixs_router: APIRouter, templates):
    @mixs_router.get("/api/chats")
    async def chat_get(current_user: dict = Depends(get_current_user)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)

        user_id = str(current_user.get("user_id"))
        ready = await a(user_id)

        return ready

    @mixs_router.get("/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_user)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)

        role = current_user.get("role")
        user_id = str(current_user.get("user_id"))

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        ready = await a(user_id)
        logging.info(f"user_id: {user_id}, is_owner: {is_owner}")
        logging.info(f"Chats fetched: {ready}")

        return templates.TemplateResponse("chats.html", {
            "request": request, "role": role, "chats": ready, "is_owner": is_owner
        })

    @mixs_router.get("/{service}/{contact_id}/messages")
    async def get_history(service: str, contact_id: str, current_user: dict = Depends(get_current_user)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)
        
        user_id = str(current_user.get("user_id"))

        history = []
        rows = await db_conn.execute_query('''
            SELECT contact_id, contact_name, user_response, created_at
            FROM chats.contact_messages
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id), fetch=True)
        if not rows:
            return {"history": []}
        
        logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            created_at = row["created_at"].isoformat()

            # Обработка contact_message
            cm = row["contact_message"]
            if cm:
                cm_dict = json.loads(cm)
                contact_atts = normalize_attachments(cm_dict.get("attachments"))
                history.append({
                    "role": "contact", 
                    "message": {
                        "text_response": cm_dict.get("content", ""),
                        "attachments": contact_atts
                    }, 
                    "created_at": created_at
                })

            # Обработка ответа пользователя
            ur = row["user_response"]
            if ur:
                ur_dict = json.loads(ur)
                user_atts = normalize_attachments(ur_dict.get("attachments"))
                history.append({
                    "role": "user", 
                    "message": {
                        "text_response": ur_dict.get("content", ""),
                        "attachments": user_atts
                    }, 
                    "created_at": created_at
                })

        return {"history": history}


    @mixs_router.post("/api/upload_attachment")
    async def upload_attachment(request: Request, file: UploadFile = File(...)):
        ctype = file.content_type
        if ctype.startswith("image/"):
            key = "image"
        elif ctype.startswith("audio/"):
            key = "audio"
        elif ctype.startswith("video/"):
            key = "video"
        else:
            key = "file"
        folder = SUBDIRS[key]
        upload_dir = os.path.join(BASE_UPLOAD, folder)

        # Проверяем и создаём
        os.makedirs(upload_dir, exist_ok=True)

        # Проверка размера файла
        max_size = 100 * 1024 * 1024
        content = await file.read()
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail="Файл слишком большой, максимум 100 МБ")
        
        # Генерируем уникальное имя файла
        ext = os.path.splitext(file.filename)[1].lower()
        unique_id = uuid.uuid4().hex
        base_name = sanitize_filename(os.path.splitext(file.filename)[0])

        # По умолчанию сохраняем под оригинальным расширением
        new_filename = f"{unique_id}_{base_name}{ext}"
        file_path = os.path.join(upload_dir, new_filename)

        # Сохраняем, конвертируя изображения в JPEG
        if key == "image" and ext not in (".svg", ".svgz"):
            try:
                image = Image.open(BytesIO(content)).convert("RGB")
                new_filename = f"{unique_id}_{base_name}.jpg"
                file_path = os.path.join(upload_dir, new_filename)
                image.save(file_path, "JPEG")
            except Exception as e:
                logging.error(f"Ошибка обработки изображения: {e}")
                with open(file_path, "wb") as f:
                    f.write(content)
        else:
            with open(file_path, "wb") as f:
                f.write(content)

        # Формируем URL для ответа
        url = f"https://mxr.kz/uploads/{folder}/{new_filename}"
        return {"url": url}

    @mixs_router.get("/uploads/{folder}/{filename}")
    async def serve_uploaded(folder: str, filename: str):
        # Проверяем, что папка разрешена
        if folder not in SUBDIRS.values():
            raise HTTPException(status_code=404, detail="Not found")
        
        # Собираем путь
        path = os.path.join(BASE_UPLOAD, folder, filename)
        if not os.path.exists(path):
            logging.error(f"Файл не найден: {path}")
            raise HTTPException(status_code=404, detail="Not found")
        
        # Получаем расширение и определяем media_type
        ext = os.path.splitext(filename)[1].lower()

        # 1) Жёсткая мапа
        media_type = EXT_TO_MIME.get(ext)
        if not media_type:
            media_type, _ = mimetypes.guess_type(filename)
        if not media_type:
            media_type = "application/octet-stream"

        if folder == "images":
            media_type = "image/jpeg"

        return FileResponse(
            path, 
            media_type=media_type, 
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Access-Control-Allow-Origin": "*"
            }
        )

    @mixs_router.websocket("/ws/user")
    async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_user)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)
        
        logging.info(f"\n\n\n WS попытка подключения, current_user={current_user} \n\n\n")

        contact_id = None
        user_id = current_user["user_id"]
        await manager_chat.connect(websocket, user_id)
        try:
            while True:
                data = await websocket.receive_json()

                message = data.get("message", {})
                contact_id = data.get("contact_id")
                if not contact_id or not isinstance(message, dict):
                    await manager_chat.send_personal_message({"error": "Invalid data"}, user_id)
                    continue

                message_content = message.get("text_response", "")
                raw_atts = message.get("attachments", [])
                attachments = normalize_attachments(raw_atts)

                if not all(isinstance(att, dict) and "type" in att and "url" in att for att in attachments):
                    await manager_chat.send_personal_message({"error": "Некорректный формат вложений"}, user_id)
                    continue

                user_response = {
                    "role": "user",
                    "content": message_content,
                    "attachments": attachments
                }
                user_response_json = json.dumps(user_response, ensure_ascii=False)
                    
                await insert_contacts(user_id, contact_id, user_response_json)
                await db_conn.execute_query('''
                    INSERT INTO chats.contact_messages 
                        (user_id, contact_id, user_response)
                    VALUES 
                        ($1, $2, $3::jsonb)
                ''', params=(user_id, contact_id, user_response_json))
                
                rows = await db_conn.execute_query('''
                    SELECT contact_name, service, access_token, phone_id
                    FROM chats.contacts
                    WHERE user_id = $1 AND contact_id = $2
                ''', params=(user_id, contact_id), fetch=True)
                if not rows:
                    logging.error(f"Собеседник с contact_id {contact_id} не найден")
                    continue

                contact_name, service, encrypted_token, phone_number_id = rows[0]
                access_token = cipher.decrypt(encrypted_token.encode()).decode()
            
                message_data = {
                    "type": "sent_message",
                    "contact_id": contact_id,
                    "message": {
                        "text_response": message_content,
                        "attachments": attachments
                    }
                }
                await manager_chat.send_personal_message(message_data, user_id)
        except WebSocketDisconnect as e:
            logging.info(f"WebSocketDisconnect: {e}")
        finally:
            manager_chat.disconnect(websocket, user_id)





    @mixs_router.post("/api/chats/{contact_id}/clear")
    async def clear_chat_history(
        contact_id: str, current_user: dict = Depends(get_current_user)
    ):
        if current_user is None:
            raise HTTPException(status_code=401)
        
        user_id = current_user.get("user_id")

        # Удаляем все сообщения этого чата
        await db_conn.execute_query('''
            DELETE FROM chats.contact_messages
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id))

        return {"status": "ok"}

    @mixs_router.delete("/api/chats/{contact_id}")
    async def delete_chat(
        contact_id: str, current_user: dict = Depends(get_current_user)
    ):
        if current_user is None:
            raise HTTPException(status_code=401)
        
        user_id = current_user.get("user_id")
        
        # Удаляем записи в обеих таблицах
        await db_conn.execute_query('''
            DELETE FROM chats.contact_messages
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id))

        await db_conn.execute_query('''
            DELETE FROM chats.contacts
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id))

        return {"status": "ok"}