import io
import os
import json
import uuid
import logging
import validators
from PIL import Image
from urllib.parse import urlparse
from typing import Dict, List, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.bots.utils.process_user_image import resize_image, compress_image
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)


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

        # 1) Считываем текущие блоки из БД
        existing_blocks = []
        row = await db_conn.execute_query(
            "SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1",
            (business_id,)
        )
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

        # 2) Валидация URL (если заполнено)
        if block_url and not validators.url(block_url):
            raise HTTPException(status_code=400, detail="Некорректный URL")
        if block_url:
            parsed = urlparse(block_url)
            if parsed.scheme not in ("http", "https"):
                raise HTTPException(status_code=400, detail="URL должен начинаться с http:// или https://")

        # 3) Если прислали файл – сохраняем его и формируем новый путь
        block_path = None
        if block_image and block_image.filename:
            try:
                # 3.1. Читаем «сырые» байты и открываем PIL-объект
                raw = await block_image.read()
                img = Image.open(io.BytesIO(raw)).convert("RGB")

                # 3.2. Жестко ресайзим до нужного размера блока
                img = resize_image(img, block_size)

                # 3.3. Сжимаем в JPEG (quality можно регулировать)
                jpeg_io = compress_image(img, quality=30, format="WEBP")
                if jpeg_io is None:
                    raise Exception("compress_image_to_bytes вернул None")

                # 3.4. Сохраняем на диск под новым именем
                filename = f"block_{business_id}_{uuid.uuid4().hex}.webp"
                fullpath = os.path.join(UPLOAD_DIR, filename)
                with open(fullpath, "wb") as f:
                    f.write(jpeg_io.getvalue())

                # 3.5. Отмечаем публичный путь
                block_path = f"/uploads_business/{filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении изображения блока: {e}")
                raise HTTPException(status_code=500, detail="Ошибка при обработке изображения")

        # 4) Если block_id пришёл – обновляем существующий блок
        if block_id:
            block = next((b for b in existing_blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(status_code=404, detail="Блок не найден")

            # 4.1) Если есть новый путь картинки – перезапишем, иначе оставим существующую
            if block_path:
                block["image"] = block_path
            else:
                # Если новая картинка не прислана, нам необходимо сохранить старый путь.
                # Он приходит в hidden-поле existing_image, но тут мы уже читали base64 -> existing_image из формы.
                # Поэтому, если у вас в форме лежало <input name="existing_image" value="…">, просто оставим block["image"] без изменения.
                block["image"] = block.get("image", existing_image)

            # 4.2) Всегда записываем новые size и bg_position и url, даже если файла нет
            block["size"] = block_size
            block["url"] = block_url or block.get("url", "")
            block["bg_position"] = bg_position or block.get("bg_position", "center center")
        else:
            # 5) Создание нового блока (если block_id не указан)
            #    Для нового блока обязательно нужен файл
            if not block_path:
                raise HTTPException(status_code=400, detail="Файл изображения обязателен для нового блока")
            new_block = {
                "id": str(uuid.uuid4()),
                "image": block_path,
                "url": block_url or "",
                "size": block_size,
                "bg_position": bg_position or "center center"
            }
            existing_blocks.append(new_block)

        # 6) Сохраняем обновлённый список блоков в БД
        await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_blocks = $2
                WHERE business_id = $1
            """, (business_id, json.dumps(existing_blocks)), fetch=False
        )

        return {"url": f"/{current_user.get('mxr')}"}

    @mix_link.post("/mixlink/delete_block")
    async def delete_block(
        payload: Dict[str, str],
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")

        business_id = current_user.get("business_id")

        # Сначала извлекаем block_id из payload
        block_id = payload.get("id")
        if not block_id:
            raise HTTPException(status_code=400, detail="ID блока обязателен")

        # Затем получаем текущее значение business_blocks из БД
        row = await db_conn.execute_query(
            "SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1",
            (business_id,)
        )

        # Парсим business_blocks как список Python
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks: List[Dict] = json.loads(raw)
                except json.JSONDecodeError:
                    logging.error(f"[delete_block] Невалидный JSON в business_blocks: {raw}")
                    existing_blocks = []
            elif isinstance(raw, list):
                existing_blocks = raw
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