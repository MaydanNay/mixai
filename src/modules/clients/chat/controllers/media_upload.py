import os
import uuid
import logging
import mimetypes
from PIL import Image
from io import BytesIO
import aiofiles
from fastapi import APIRouter
from fastapi.responses import FileResponse
from fastapi import HTTPException, UploadFile, File

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import WSCONN_BUSINESS
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.chat.utils.chat_utils import SUBDIRS, EXT_TO_MIME, sanitize_filename, normalize_attachments

# Создаём все возможные папки раз и навсегда
BASE_UPLOAD = ".uploads/business/chats"
for d in SUBDIRS.values():
    os.makedirs(os.path.join(BASE_UPLOAD, d), exist_ok=True)


def media_upload(mixs_router: APIRouter, templates):
    @mixs_router.post("/api/upload_attachment")
    async def upload_attachment(file: UploadFile = File(...)):
        ctype = file.content_type or "application/octet-stream"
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
        os.makedirs(upload_dir, exist_ok=True)

        # Ограничение максимального размера (100MB)
        max_size = 100 * 1024 * 1024

        # Название файла
        orig_name = file.filename

        # Генерируем уникальное имя файла
        base_name = sanitize_filename(os.path.splitext(orig_name)[0])
        ext = os.path.splitext(orig_name)[1].lower() or ""
        unique_id = uuid.uuid4().hex
        new_filename = f"{unique_id}_{base_name}{ext or ''}"
        file_path = os.path.join(upload_dir, new_filename)

        # Сохраняем, конвертируя изображения в JPEG
        if key == "image" and ext not in (".svg", ".svgz"):
            content = await file.read()
            if len(content) > max_size:
                raise HTTPException(status_code=400, detail="Файл слишком большой, максимум 100 МБ")

            try:
                image = Image.open(BytesIO(content)).convert("RGB")
                new_filename = f"{unique_id}_{base_name}.jpg"
                file_path = os.path.join(upload_dir, new_filename)
                image.save(file_path, "JPEG")
            except Exception as e:
                logging.error(f"Ошибка обработки изображения: {e}")
                async with aiofiles.open(file_path, 'wb') as f:
                    await f.write(content)
        else:
            # Потоковая запись для остальных типов (чтобы не держать весь файл в памяти)
            size = 0
            async with aiofiles.open(file_path, 'wb') as out_f:
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_size:
                        await out_f.close()
                        os.remove(file_path)
                        raise HTTPException(status_code=400, detail="Файл слишком большой, максимум 100 МБ")
                    await out_f.write(chunk)

        # Формируем URL для ответа
        url = f"https://mxr.kz/uploads/{folder}/{new_filename}"

        return {"url": url, "name": orig_name}


    @mixs_router.get("/uploads/{folder}/{filename}")
    async def serve_uploaded(folder: str, filename: str):
        if folder not in SUBDIRS.values():
            raise HTTPException(status_code=404, detail="Not found")
        
        # Собираем путь
        path = os.path.join(BASE_UPLOAD, folder, filename)
        if not os.path.exists(path):
            logging.error(f"Файл не найден: {path}")
            raise HTTPException(status_code=404, detail="Not found")
        
        # Получаем расширение и определяем media_type
        ext = os.path.splitext(filename)[1].lower()

        # Жёсткая мапа
        media_type = EXT_TO_MIME.get(ext)
        if not media_type:
            media_type, _ = mimetypes.guess_type(filename)
        if not media_type:
            media_type = "application/octet-stream"

        if folder == "images":
            media_type = "image/jpeg"

        disposition = 'attachment'
        if media_type == 'application/pdf':
            disposition = 'inline'

        return FileResponse(
            path, 
            media_type=media_type, 
            headers={
                "Content-Disposition": f'{disposition}; filename="{filename}"',
                "Access-Control-Allow-Origin": "*"
            }
        )