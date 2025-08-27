import os
import time
import uuid
import base64
import logging
import aiofiles
import mimetypes
from PIL import Image
from io import BytesIO
from fastapi import APIRouter
from fastapi.responses import FileResponse
from fastapi import HTTPException, UploadFile, File

from src.modules.clients.chat.utils.chat_utils import SUBDIRS, EXT_TO_MIME, sanitize_filename, normalize_attachments

# Создаём все возможные папки раз и навсегда
BASE_UPLOAD = ".uploads/business/chats"
for d in SUBDIRS.values():
    os.makedirs(os.path.join(BASE_UPLOAD, d), exist_ok=True)


DELETION_DELAY = 12 * 60 * 60

async def save_base64_file(
    user_id: str,
    b64: str,
    filename: str | None = None,
    mimetype: str | None = None,
    subfolder: str = "files"
):
    """Сохраняет base64-строку как файл и возвращает {"file_name": ..., "public_url": ...}
    Не пытается распознавать содержимое — просто пишет бинары.
    """
    if not b64:
        return None

    # очистка data: URI
    if isinstance(b64, str) and b64.startswith('data:'):
        try:
            b64 = b64.split(',', 1)[1]
        except Exception:
            logging.warning("save_base64_file: malformed data URI")
            return None

    try:
        content = base64.b64decode(b64)
    except Exception as e:
        logging.error(f"save_base64_file: base64 decode failed: {e}")
        return None

    # формируем имя и папку
    filename = filename or f"{user_id}_{uuid.uuid4().hex}"
    # сохранение в .uploads/business/chats (или другой папке по твоему проекту)
    UPLOAD_ROOT = os.path.join(os.getcwd(), '.uploads', 'business', 'chats')
    target_folder = os.path.join(UPLOAD_ROOT, subfolder)
    os.makedirs(target_folder, exist_ok=True)

    out_name = f"{int(time.time())}-{uuid.uuid4().hex}-{filename}"
    out_path = os.path.join(target_folder, out_name)

    try:
        async with aiofiles.open(out_path, 'wb') as f:
            await f.write(content)
    except Exception as e:
        logging.exception(f"save_base64_file: write failed: {e}")
        return None

    # публичный URL — подстрой под ту схему, которую ты используешь
    url_images = os.getenv('URL_IMAGES', 'https://mxr.kz')
    # здесь предполагаем маршрут /uploads/{subfolder}/{filename}
    public_url = f"{url_images}/uploads/{subfolder}/{out_name}"

    # отложенное удаление
    # asyncio.create_task(delayed_delete(out_path))

    return {"file_name": out_name, "public_url": public_url, "mimetype": mimetype}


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