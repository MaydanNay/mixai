import os
import json
import uuid
import logging
import aiofiles
from urllib.parse import urlparse
from typing import Any, Dict, List, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Body, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Размеры блоков (пока не используется в коде, но оставляем для будущего)
SIZE_MAP = {"large": (1520, 720), "small": (360, 360),}

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def extract_youtube_id(url: str) -> Optional[str]:
    parsed = urlparse(url)
    if parsed.hostname in ("youtu.be",):
        return parsed.path[1:]
    if parsed.hostname in ("www.youtube.com", "youtube.com"):
        if parsed.path == "/watch":
            from urllib.parse import parse_qs
            qs = parse_qs(parsed.query)
            return qs.get("v", [None])[0]
        if parsed.path.startswith("/embed/"):
            return parsed.path.split("/")[2]
    return None


def block(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.post("/mixlink/save_block")
    async def save_block(
        request: Request,
        block_type: str = Form(...),
        block_id: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_entity),

        # Для text
        title: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        align: Optional[str] = Form(None),
        size: Optional[str] = Form(None),

        # Для youtube
        url: Optional[str] = Form(None),
        display_type: Optional[str] = Form(None),

        # Для image
        block_image: Optional[UploadFile] = File(None),
        block_url: Optional[str] = Form(None),
        bg_position: Optional[str] = Form(None),
        existing_image: Optional[str] = Form(None),
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user["mxr"]

        # Получаем и парсим текущие блоки
        row = await db_conn.execute_query("""
            SELECT blocks FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
        raw = row[0].get("blocks") if row else None
        try:
            blocks: List[Dict[str, Any]] = json.loads(raw) if raw else []
        except json.JSONDecodeError:
            blocks = []

        # Ищем существующий или подготавливаем новый
        if block_id:
            block = next((b for b in blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(status_code=404, detail="Блок не найден")
        else:
            # Вычисляем текущий максимум order
            existing_orders = [b.get("order", 0) for b in blocks]
            max_order = max(existing_orders) if existing_orders else -1

            # Создаём новый блок с порядком max_order+1
            block = {
                "id": str(uuid.uuid4()),
                "type": block_type,
                "order": max_order + 1
            }
            blocks.append(block)

        # Заполняем поля по типу
        if block_type == "text":
            block.update({
                "title": title or "",
                "description": description or "",
                "align": align or "left",
                "size": size or "large",
            })
        elif block_type == "youtube":
            video_id = extract_youtube_id(url)
            block.update({
                "url": url,
                "video_id": video_id,
                "display_type": display_type or "default",
            })

        elif block_type == "image":
            image_path = None
            if block_image and block_image.filename:
                raw = await block_image.read()

                # Генерируем уникальное имя файла с оригинальным расширением
                orig_ext = os.path.splitext(block_image.filename)[1]
                filename = f"block_{mxr}_{uuid.uuid4().hex}{orig_ext}"
                save_path = os.path.join(UPLOAD_DIR, filename)
                
                # Сохраняем файл без изменений
                async with aiofiles.open(save_path, "wb") as f:
                    await f.write(raw)

                image_path = f"/uploads_business/{filename}"

            # При редактировании без нового файла
            if block_id and not image_path:
                image_path = block.get("image", existing_image)

            if not block_id and not image_path:
                raise HTTPException(status_code=400, detail="Файл обязателен для нового блока")

            block.update({
                "image": image_path,
                "url": block_url or "",
                "bg_position": bg_position or "center center",
                "size": size or "large",
            })
        else:
            raise HTTPException(status_code=400, detail=f"Неизвестный тип блока: {block_type}")

        # Сохраняем обновлённый JSON обратно
        await db_conn.execute_query("""
            UPDATE mxr.mixlink
                SET blocks = $2
            WHERE mxr = $1
        """, params=(mxr, json.dumps(blocks)), fetch=False)

        return {"block": block}



    @mix_link.delete("/mixlink/delete_block")
    async def delete_block(
        request: Request, payload: Dict[str, str] = Body(...), current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user.get("mxr")

        # Сначала извлекаем block_id из payload
        block_id = payload.get("id")
        if not block_id:
            raise HTTPException(status_code=400, detail="ID блока отсутствует в запросе")

        # Затем получаем текущее значение blocks из БД
        row = await db_conn.execute_query("""
            SELECT blocks FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
    
        if row and row[0].get("blocks") is not None:
            raw = row[0]["blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks: List[Dict] = json.loads(raw)
                except json.JSONDecodeError:
                    logging.error(f"[delete_block] Невалидный JSON в blocks: {raw}")
                    existing_blocks = []
            else:
                logging.error(f"[delete_block] Unexpected type for blocks: {type(raw)}")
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
                UPDATE mxr.mixlink
                    SET blocks = $2
                WHERE mxr = $1
            """, (mxr, json.dumps(existing_blocks)), fetch=False)
        except Exception as e:
            logging.error(f"[delete_block] Ошибка при обновлении blocks: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при обновлении блоков в базе")

        return {"status": "ok"}
    







        
    @mix_link.post("/mixlink/save_gallery")
    async def save_gallery(
        request: Request,
        block_id: Optional[str] = Form(None),
        existing_images: Optional[str] = Form("[]"),
        order: Optional[str] = Form(None),
        cover_index: Optional[str] = Form(None),
        images: List[UploadFile] = File(None),
        current_user: dict = Depends(get_current_entity)
    ):
        """
        Сохранение галереи. Параметры:
        - block_id (optional) — редактирование
        - existing_images — JSON array [{id, url, is_cover}]
        - images — новые файлы (могут быть несколько)
        - order — JSON array текущего порядка (смешанные id/null)
        - cover_index — индекс в итоговом порядке, который должен быть основным
        """
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        mxr = current_user["mxr"]

        # Получаем блоки
        row = await db_conn.execute_query("SELECT blocks FROM mxr.mixlink WHERE mxr = $1", (mxr,))
        raw = row[0].get("blocks") if row else None
        try:
            blocks = json.loads(raw) if raw else []
        except json.JSONDecodeError:
            blocks = []

        # Найти или создать блок
        if block_id:
            block = next((b for b in blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(status_code=404, detail="Блок не найден")
        else:
            existing_orders = [b.get("order", 0) for b in blocks]
            max_order = max(existing_orders) if existing_orders else -1
            block = {"id": str(uuid.uuid4()), "type": "gallery", "order": max_order + 1, "images": []}
            blocks.append(block)

        # Парсим существующие метаданные (которые клиент прислал как retained)
        try:
            kept = json.loads(existing_images or "[]")
        except json.JSONDecodeError:
            kept = []

        # Сначала создаём финальный список, в котором сначала идут элементы из order,
        # но так как client отправляет order как список id/null, мы пройдём по image slot-ам
        # Более простая логика: возьмём kept (с url/id/is_cover), затем добавим новые файлы в конец.
        final_images = []

        # 1) добавляем kept в том порядке, в котором пришли
        for k in kept:
            final_images.append({
                "id": k.get("id") or str(uuid.uuid4()),
                "url": k.get("url"),
                "is_cover": bool(k.get("is_cover", False))
            })

        # 2) сохраняем новые файлы (images) и добавляем
        if images:
            for up in images:
                if up and up.filename:
                    raw_bytes = await up.read()
                    orig_ext = os.path.splitext(up.filename)[1] or ".webp"
                    filename = f"gallery_{mxr}_{uuid.uuid4().hex}{orig_ext}"
                    save_path = os.path.join(UPLOAD_DIR, filename)
                    async with aiofiles.open(save_path, "wb") as f:
                        await f.write(raw_bytes)
                    url = f"/uploads_business/{filename}"
                    final_images.append({
                        "id": str(uuid.uuid4()),
                        "url": url,
                        "is_cover": False
                    })

        # 3) если cover_index указан — расставим флаг
        try:
            cidx = int(cover_index) if cover_index is not None else None
        except Exception:
            cidx = None

        for idx, im in enumerate(final_images):
            im["order"] = idx
            im["is_cover"] = (idx == cidx) if cidx is not None else bool(im.get("is_cover", False))

        # если ни один не отмечен - берем первый
        if not any(i.get("is_cover") for i in final_images) and final_images:
            final_images[0]["is_cover"] = True

        # Обновляем block
        block["images"] = final_images

        # Сохраняем обратно в БД
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET blocks = $2
                WHERE mxr = $1
            """, (mxr, json.dumps(blocks)), fetch=False)
        except Exception as e:
            logging.error(f"[save_gallery] Ошибка при обновлении blocks: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при обновлении блоков в базе")

        return {"block": block}