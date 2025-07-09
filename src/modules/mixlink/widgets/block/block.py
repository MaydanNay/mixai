import io
import os
import json
import uuid
import logging
import aiofiles
import validators
from PIL import Image
from urllib.parse import urlparse
from typing import Dict, List, Optional
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Body, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.bots.utils.process_user_image import compress_image
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)
SIZE_MAP = {"large": (1520, 720), "small": (360, 360),}

def block(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.post("/mixlink/save_block")
    async def save_block(
        request: Request,
        block_image: UploadFile = File(None),
        block_url: str = Form(None),
        block_size: str = Form(...),
        bg_position: str = Form(None),
        block_id: Optional[str] = Form(None),
        existing_image: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Считываем текущие блоки из БД
        existing_blocks = []
        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks = json.loads(raw)
                except json.JSONDecodeError:
                    existing_blocks = []
            elif isinstance(raw, list):
                existing_blocks = raw
            else:
                existing_blocks = []
        else:
            existing_blocks = []

        # Валидация URL (если заполнено)
        if block_url and not validators.url(block_url):
            raise HTTPException(status_code=400, detail="Некорректный URL")
        if block_url:
            parsed = urlparse(block_url)
            if parsed.scheme not in ("http", "https"):
                raise HTTPException(status_code=400, detail="URL должен начинаться с http:// или https://")

        # Если прислали файл – сохраняем его и формируем новый путь
        block_path = None
        if block_image and block_image.filename:
            try:
                # Читаем «сырые» байты и открываем PIL-объект
                raw = await block_image.read()
                orig_size = len(raw)
                logging.info(f"[save_block] Исходный размер файла: {orig_size} байт")
                img = Image.open(io.BytesIO(raw)).convert("RGB")

                # Физический ресайз под large/small
                target_w, target_h = SIZE_MAP.get(block_size, SIZE_MAP["large"])
                orig_w, orig_h = img.size
                ratio = min(target_w/orig_w, target_h/orig_h)
                if ratio < 1:
                    new_w, new_h = int(orig_w*ratio), int(orig_h*ratio)
                    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                    logging.info(f"[save_block] Оригинал {orig_w}×{orig_h} сжато до {new_w}×{new_h}")
                else:
                    logging.info(f"[save_block] Оригинал {orig_w}×{orig_h} уже меньше {target_w}×{target_h}")

                # Сжимаем её в JPEG
                orig_pixels = orig_w * orig_h
                if orig_pixels > 500_000:
                    q = 95
                elif orig_pixels > 200_000:
                    q = 85
                else:
                    q = 70
                buf = compress_image(img, quality=q, format="JPEG")
                if buf is None:
                    raise HTTPException(500, "Не удалось сжать изображение")
                compressed_size = buf.getbuffer().nbytes
                logging.info(f"[save_block] Размер после компрессии: {compressed_size} байт")

                filename = f"block_{business_id}_{uuid.uuid4().hex}.jpg"
                save_path = os.path.join(UPLOAD_DIR, filename)
                async with aiofiles.open(save_path, 'wb') as f:
                    await f.write(buf.getvalue())

                file_on_disk_size = os.path.getsize(save_path)
                logging.info(f"[save_block] Размер файла на диске: {file_on_disk_size} байт")

                # Отмечаем публичный путь
                block_path = f"/uploads_business/{filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении изображения блока: {e}")
                raise HTTPException(status_code=500, detail="Ошибка при обработке изображения")

        # Если block_id пришёл – обновляем существующий блок
        if block_id:
            block = next((b for b in existing_blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(status_code=404, detail="Блок не найден")

            # Если есть новый путь картинки – перезапишем, иначе оставим существующую
            if block_path:
                block["image"] = block_path
            else:
                block["image"] = block.get("image", existing_image)

            # Всегда записываем новые size и bg_position и url, даже если файла нет
            block["size"] = block_size
            block["url"] = block_url or block.get("url", "")
            block["bg_position"] = bg_position or block.get("bg_position", "center center")
        else:
            if not block_path:
                raise HTTPException(status_code=400, detail="Файл изображения обязателен для нового блока")
            
            # Перед вставкой: перебираем все существующие и смещаем их order+1
            for b in existing_blocks:
                if b.get("order") is not None:
                    b["order"] += 1

            new_block = {
                "id": str(uuid.uuid4()),
                "image": block_path,
                "url": block_url or "",
                "size": block_size,
                "bg_position": bg_position or "center center",
                "order": 0
            }
            existing_blocks.append(new_block)

        # Сохраняем обновлённый список блоков в БД
        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_blocks = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(existing_blocks)), fetch=False)

        return {"url": "/mixlink"}


    @mix_link.delete("/mixlink/delete_block")
    async def delete_block(
        payload: Dict[str, str] = Body(...),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Сначала извлекаем block_id из payload
        block_id = payload.get("id")
        if not block_id:
            raise HTTPException(status_code=400, detail="ID блока отсутствует в запросе")

        # Затем получаем текущее значение business_blocks из БД
        row = await db_conn.execute_query("""
                SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
            """, (business_id,))
    
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks: List[Dict] = json.loads(raw)
                except json.JSONDecodeError:
                    logging.error(f"[delete_block] Невалидный JSON в business_blocks: {raw}")
                    existing_blocks = []
            # elif isinstance(raw, list):
            #     existing_blocks = raw
            else:
                logging.error(f"[delete_block] Unexpected type for business_blocks: {type(raw)}")
                existing_blocks = []
        else:
            existing_blocks = []

        # Логируем уже после того, как block_id и existing_blocks определены
        logging.info(f"[delete_block] Получен ID = {block_id}, имеющиеся блоки: {existing_blocks}")

        # Находим и удаляем блок
        block_to_delete = next((block for block in existing_blocks if block.get("id") == block_id), None)
        if not block_to_delete:
            raise HTTPException(status_code=404, detail="Блок не найден")
        existing_blocks.remove(block_to_delete)

        # Переустановим корректный order у оставшихся:
        for idx, b in enumerate(sorted(existing_blocks, key=lambda x: (x.get("order") is None, x.get("order") or 0))):
            b["order"] = idx

        # Сохраняем обратно в БД
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_blocks = $2
                WHERE business_id = $1
            """, (business_id, json.dumps(existing_blocks)), fetch=False)
        except Exception as e:
            logging.error(f"[delete_block] Ошибка при обновлении business_blocks: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при обновлении блоков в базе")

        return {"status": "ok"}