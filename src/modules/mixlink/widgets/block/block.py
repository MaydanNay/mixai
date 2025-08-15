import io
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

import aiofiles
import os
import uuid
import json
import logging
from typing import List, Optional, Dict, Any
from fastapi import Form, File, UploadFile
from starlette.concurrency import run_in_threadpool
from PIL import Image

# Размеры блоков (пока не используется в коде, но оставляем для будущего)
SIZE_MAP = {"large": (1520, 720), "small": (360, 360),}

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

THUMB_SIZE = (360, 240)
WEBP_QUALITY = 85

async def _save_image_bytes_to_files(raw_bytes: bytes, basename: str, upload_dir: str):
    """
    Сохраняет исходный файл + генерирует webp и thumbnail.
    Возвращает (url, thumb_url)
    """
    def process():
        try:
            img = Image.open(io.BytesIO(raw_bytes))
            if img.mode != "RGB":
                img = img.convert("RGB")
            # main webp (resized if huge)
            maxw = 1920
            if img.width > maxw:
                ratio = maxw / img.width
                img_resized = img.resize((int(img.width * ratio), int(img.height * ratio)), Image.LANCZOS)
            else:
                img_resized = img

            main_buf = io.BytesIO()
            img_resized.save(main_buf, format="WEBP", quality=WEBP_QUALITY, method=6)
            main_buf.seek(0)

            # thumb
            thumb = img_resized.copy()
            thumb.thumbnail(THUMB_SIZE, Image.LANCZOS)
            thumb_buf = io.BytesIO()
            thumb.save(thumb_buf, format="WEBP", quality=70, method=6)
            thumb_buf.seek(0)

            return main_buf.read(), thumb_buf.read()
        except Exception as e:
            logging.exception("[image process] failed")
            raise

    main_bytes, thumb_bytes = await run_in_threadpool(process)
    # write files
    main_name = f"{basename}.webp"
    thumb_name = f"{basename}_thumb.webp"
    main_path = os.path.join(UPLOAD_DIR, main_name)
    thumb_path = os.path.join(UPLOAD_DIR, thumb_name)
    async with aiofiles.open(main_path, "wb") as f:
        await f.write(main_bytes)
    async with aiofiles.open(thumb_path, "wb") as f:
        await f.write(thumb_bytes)
    return f"/uploads_business/{main_name}", f"/uploads_business/{thumb_name}"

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
        title: Optional[str] = Form(None),
        size: Optional[str] = Form(None),
        existing_images: Optional[str] = Form("[]"),
        order: Optional[str] = Form(None),
        cover_index: Optional[str] = Form(None),
        new_images_meta: Optional[str] = Form("[]"),
        images: List[UploadFile] = File(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        mxr = current_user["mxr"]

        # get blocks
        row = await db_conn.execute_query("""
            SELECT blocks FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
        raw = row[0].get("blocks") if row else None
        try:
            blocks = json.loads(raw) if raw else []
        except Exception:
            blocks = []

        # find or create block
        if block_id:
            block = next((b for b in blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(status_code=404, detail="Блок не найден")
        else:
            existing_orders = [b.get("order", 0) for b in blocks]
            max_order = max(existing_orders) if existing_orders else -1
            # validate size
            valid_sizes = {"small", "large"}
            chosen_size = size if (isinstance(size, str) and size in valid_sizes) else "large"
            block = {
                "id": str(uuid.uuid4()),
                "type": "gallery",
                "order": max_order + 1,
                "images": [],
                "title": "",
                "size": chosen_size
            }
            blocks.append(block)

        # update title if provided (or keep existing)
        if title is not None:
            block['title'] = title

        # update size if provided and valid
        if size is not None:
            valid_sizes = {"small", "large"}
            if isinstance(size, str) and size in valid_sizes:
                block['size'] = size

        # parse inputs
        try:
            kept = json.loads(existing_images or "[]")
        except Exception:
            kept = []

        try:
            new_meta = json.loads(new_images_meta or "[]")
        except Exception:
            new_meta = []

        # Build final_images preserving order param if provided
        final_images: List[Dict[str, Any]] = []

        # Add kept images in the order client sent (kept array assumed already in current order)
        for k in kept:
            final_images.append({
                "id": k.get("id") or str(uuid.uuid4()),
                "url": k.get("url"),
                "thumb_url": k.get("thumb_url") or k.get("url"),
                "is_cover": bool(k.get("is_cover", False)),
                "caption": k.get("caption", "") or "",
                "alt": k.get("alt", "") or ""
            })

        # Save new uploaded files (images) aligned with new_meta
        # images may be None
        saved_files: List[str] = []
        if images:
            for idx, up in enumerate(images):
                if up and up.filename:
                    raw_bytes = await up.read()
                    base = f"gallery_{mxr}_{uuid.uuid4().hex}"
                    try:
                        url, thumb = await _save_image_bytes_to_files(raw_bytes, base, UPLOAD_DIR)
                        # собираем относительные пути для возможного удаления
                        saved_files.append(url)
                        saved_files.append(thumb)
                    except Exception as e:
                        logging.error(f"[save_gallery] Ошибка обработки изображения: {e}")
                        # cleanup any already saved files
                        for p in saved_files:
                            try:
                                fp = os.path.join(UPLOAD_DIR, os.path.basename(p))
                                if os.path.exists(fp):
                                    os.remove(fp)
                            except Exception:
                                logging.warning(f"Не удалось удалить временный файл {p}")
                        raise HTTPException(status_code=500, detail="Ошибка при обработке изображения")

                    meta = new_meta[idx] if idx < len(new_meta) else {}
                    final_images.append({
                        "id": str(uuid.uuid4()),
                        "url": url,
                        "thumb_url": thumb,
                        "is_cover": bool(meta.get("is_cover", False)),
                        "caption": meta.get("caption", "") or "",
                        "alt": meta.get("alt", "") or ""
                    })


        # If order param provided - reorder final_images: order is list of ids or null placeholders;
        # If order param provided - reorder final_images: order is list of ids or null placeholders;
        if order:
            try:
                desired = json.loads(order)
                # map of id->image
                id_map = {im.get("id"): im for im in final_images if im.get("id")}
                # copy of final_images to serve as a queue for filling empty/unknown slots
                remaining = final_images.copy()
                used = set()
                result = []

                for slot in desired:
                    if slot and slot in id_map and slot not in used:
                        result.append(id_map[slot])
                        used.add(slot)
                    else:
                        # take next unused from remaining
                        next_item = None
                        while remaining:
                            cand = remaining.pop(0)
                            cid = cand.get("id")
                            if cid not in used:
                                next_item = cand
                                used.add(cid)
                                break
                        if next_item:
                            result.append(next_item)
                        # else - ничего подходящего, пропускаем слот

                # append any remaining items not yet used
                for im in final_images:
                    cid = im.get("id")
                    if cid not in used:
                        result.append(im)

                final_images = result
            except Exception:
                pass



        # apply cover_index if provided
        try:
            cidx = int(cover_index) if cover_index is not None else None
        except Exception:
            cidx = None

        for idx, im in enumerate(final_images):
            im["order"] = idx
            im["is_cover"] = (idx == cidx) if cidx is not None else bool(im.get("is_cover", False))

        if not any(i.get("is_cover") for i in final_images) and final_images:
            final_images[0]["is_cover"] = True

        # update block
        block["images"] = final_images

        # save blocks to db
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET blocks = $2
                WHERE mxr = $1
            """, (mxr, json.dumps(blocks)), fetch=False)
        except Exception as e:
            logging.error(f"[save_gallery] Ошибка при обновлении blocks: {e}")
            # cleanup saved files if any (rollback)
            try:
                for p in saved_files:
                    fp = os.path.join(UPLOAD_DIR, os.path.basename(p))
                    if os.path.exists(fp):
                        os.remove(fp)
            except Exception as cleanup_err:
                logging.warning(f"[save_gallery] Ошибка при очистке файлов после падения БД: {cleanup_err}")
            raise HTTPException(status_code=500, detail="Ошибка при обновлении блоков в базе")

        return {"block": block}


    @mix_link.delete("/mixlink/delete_gallery_image")
    async def delete_gallery_image(request: Request, payload: Dict[str, str] = Body(...), current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        mxr = current_user.get("mxr")
        image_id = payload.get("image_id")
        block_id = payload.get("block_id")
        if not image_id or not block_id:
            raise HTTPException(status_code=400, detail="image_id и block_id обязательны")

        row = await db_conn.execute_query("SELECT blocks FROM mxr.mixlink WHERE mxr = $1", (mxr,))
        raw = row[0].get("blocks") if row else None
        try:
            blocks = json.loads(raw) if raw else []
        except Exception:
            blocks = []

        block = next((b for b in blocks if b.get("id") == block_id), None)
        if not block:
            raise HTTPException(status_code=404, detail="Блок не найден")

        imgs = block.get("images", [])
        target = next((i for i in imgs if i.get("id") == image_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Изображение не найдено")

        # удаляем файлы с диска (если лежат в UPLOAD_DIR и путь начинается с /uploads_business/)
        try:
            for key in ("url","thumb_url"):
                p = target.get(key)
                if p and p.startswith("/uploads_business/"):
                    fp = os.path.join(UPLOAD_DIR, os.path.basename(p))
                    try:
                        os.remove(fp)
                    except Exception:
                        logging.warning(f"Не удалось удалить файл {fp}")
        except Exception as e:
            logging.warning(f"[delete_gallery_image] file delete error: {e}")

        imgs.remove(target)
        # reindex orders
        for idx, im in enumerate(sorted(imgs, key=lambda x: x.get("order", 0))):
            im["order"] = idx

        # if no cover left -> set first
        if imgs and not any(i.get("is_cover") for i in imgs):
            imgs[0]["is_cover"] = True

        block["images"] = imgs

        try:
            await db_conn.execute_query("UPDATE mxr.mixlink SET blocks = $2 WHERE mxr = $1", (mxr, json.dumps(blocks)), fetch=False)
        except Exception as e:
            logging.error(f"[delete_gallery_image] Ошибка при обновлении blocks: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при сохранении")

        return {"status":"ok"}
