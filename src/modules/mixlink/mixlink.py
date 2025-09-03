import io
import os
import json
import logging
import re
import uuid
from PIL import Image, ImageOps
from typing import Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_platform_icon(url):
    platforms = {
        'youtube': '/mixlink/widgets/images/youtube.png',
        'pinterest': '/mixlink/widgets/images/pinterest.png',
        'instagram': '/mixlink/widgets/images/instagram.png',
        'whatsapp': '/mixlink/widgets/images/whatsapp.png',
        'telegram': '/mixlink/widgets/images/telegram.png',
        'artstation': '/mixlink/widgets/images/artstation.png',
        'behance': '/mixlink/widgets/images/behance.png',
        'facebook': '/mixlink/widgets/images/facebook.png',
        'spotify': '/mixlink/widgets/images/spotify.png',
        'tiktok': '/mixlink/widgets/images/tiktok.png',
    }
    for key in platforms:
        if key in url.lower():
            return platforms[key]
        
    return '/mixlink/widgets/images/link.png'


def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        mxr = current_user.get("mxr")
        role = current_user.get("role")
        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))

        data_mixlink = row[0]

        # Извлекаем из базы текущее значение links
        existing_links = []
        if data_mixlink and data_mixlink.get("links") is not None:
            business_links_data = data_mixlink["links"]
            if isinstance(business_links_data, str):
                try:
                    existing_links = json.loads(business_links_data)
                except json.JSONDecodeError:
                    existing_links = []
            # else:
                # existing_links = []
        
        for link in existing_links:
            if isinstance(link, dict) and 'url' in link:
                link['icon'] = get_platform_icon(link['url'])

        # Вычитываем поле blocks из БД
        blocks = []
        if data_mixlink and data_mixlink.get("blocks") is not None:
            raw = data_mixlink["blocks"]
            if isinstance(raw, str):
                try:
                    blocks = json.loads(raw)
                    blocks = sorted(blocks, key=lambda b: b.get("order", 0))
                except json.JSONDecodeError:
                    blocks = []
            else:
                blocks = []

        # Определение тарифа
        tariff = "mixboost"
        mixboost = False
        mixsinergy = False
        if tariff == "mixboost":
            mixboost = True
        elif tariff == "mixsinergy":
            mixsinergy = True

        if role == "business":
            mixlink_name = data_mixlink.get("mixlink_name") or current_user.get("business_name")
        elif role == "manager":
            mixlink_name = data_mixlink.get("mixlink_name") or current_user.get("manager_name")
        else:
            mixlink_name = data_mixlink.get("mixlink_name") or current_user.get("user_name")

        try:
            return templates.TemplateResponse("basic/html/main.html", {
                "request": request,
                "role": current_user.get("role"),
                "is_business": current_user.get("is_business"),
                "current_user": current_user,
                "mxr": data_mixlink.get("mxr"),
                "business_name": mixlink_name,
                "description": data_mixlink.get("mixlink_description") or "",
                "cover_image": data_mixlink.get("profile_cover_image") or None,
                "cover_bg_position": data_mixlink.get("profile_cover_position"),
                "avatar_image": data_mixlink.get("profile_avatar_image") or None,
                "links": existing_links,
                "blocks": blocks,
                "mixboost": mixboost,
                "mixsinergy": mixsinergy
            })
        except Exception as e:
            logging.error(f"Ошибка получения данных из куки: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка получения данных из куки: {str(e)}")


    
    @mix_link.post("/mixlink/save")
    async def save_mixlink(
        request: Request,
        mxr: Optional[str] = Form(None),
        business_name: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        blocks_order: Optional[str] = Form(None),
        cover_bg_position: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        mxr = current_user.get("mxr")
        safe_mxr = re.sub(r'[^0-9A-Za-z_.-]', '_', str(mxr or 'unknown'))

        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Страница не найдена")
        
        data_mixlink = row[0]

        # Достанем старые значения из data_mixlink
        old_mxr = data_mixlink.get("mxr")
        old_business_name = data_mixlink.get("mixlink_name") or current_user.get("user_name")
        old_description = data_mixlink.get("mixlink_description") or None
        old_cover = data_mixlink.get("profile_cover_image") or None
        old_avatar = data_mixlink.get("profile_avatar_image") or None
        old_position = data_mixlink.get("profile_cover_position")
        new_current_cover_position = cover_bg_position.strip() if cover_bg_position else old_position

        # Обновляем mxr
        if mxr is not None and mxr.strip():
            new_mxr = mxr.strip()
        else:
            new_mxr = old_mxr

        # Обновляем description
        if business_name is not None:
            new_business_name = business_name.strip()
        else:
            new_business_name = old_business_name

        # Обновляем description
        if description is not None:
            new_description = description.strip()
        else:
            new_description = old_description

        # # fallback для ресэмплинга
        # resample_attr = getattr(Image, "Resampling", None)
        # try:
        #     RESAMPLE_FILTER = Image.Resampling.LANCZOS
        # except AttributeError:
        #     RESAMPLE_FILTER = Image.LANCZOS
        # RESAMPLE_FILTER = getattr(resample_attr, "LANCZOS", RESAMPLE_FILTER) if resample_attr else Image.LANCZOS

        # безопасный и понятный вариант — работает и на новых, и на старых версиях Pillow
        try:
            RESAMPLE_FILTER = Image.Resampling.LANCZOS
        except AttributeError:
            RESAMPLE_FILTER = Image.LANCZOS

        # Обрабатываем новую обложку (cover_image)
        current_cover = old_cover
        if cover_image and cover_image.filename:
            try:
                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))
                image = ImageOps.exif_transpose(image)

                # Конвертируем в RGB (для JPG/WEBP)
                # if image.mode not in ("RGB", "RGBA"):
                    # image = image.convert("RGB")

                # Ресайз
                # if image.width > 3840 or image.height > 2160:
                #     image = image.resize((image.width // 4, image.height // 4), Image.Resampling.LANCZOS)
                # elif image.width > 2560 or image.height > 1440:
                #     image = image.resize((image.width // 3, image.height // 3), Image.Resampling.LANCZOS)
                # elif image.width > 1280 or image.height > 720:
                #     image = image.resize((image.width // 2, image.height // 2), Image.Resampling.LANCZOS)

                # Ограничение максимального размера (только чтобы не хранить гиганты)
                MAX_W, MAX_H = 3840, 2160
                if image.width > MAX_W or image.height > MAX_H:
                    scale = max(image.width / MAX_W, image.height / MAX_H)
                    new_size = (int(image.width / scale), int(image.height / scale))
                    image = image.resize(new_size, RESAMPLE_FILTER)

                output_buffer = io.BytesIO()
                orig_ext = os.path.splitext(cover_image.filename)[1].lower()
                
                # Попытка определить оригинальный формат (Image.format может быть None после трансформации)
                if orig_ext in ('.jpg', '.jpeg'):
                    if image.mode == 'RGBA':
                        image = image.convert('RGB')
                    elif image.mode not in ('RGB',):
                        image = image.convert('RGB')
                    image.save(output_buffer, format='JPEG', quality=95, optimize=True, progressive=True)
                    out_ext = 'jpg'
                elif orig_ext == '.png':
                    if image.mode not in ('RGBA', 'RGB'):
                        image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
                    image.save(output_buffer, format='PNG', optimize=True)
                    out_ext = 'png'
                else:
                    if image.mode == 'RGBA':
                        image.save(output_buffer, format='WEBP', quality=100, method=6)
                    else:
                        image = image.convert('RGB')
                        image.save(output_buffer, format='WEBP', quality=100, method=6)
                    out_ext = 'webp'

                output_buffer.seek(0)
                base_name = os.path.splitext(os.path.basename(cover_image.filename))[0]
                safe_name = re.sub(r'[^0-9A-Za-z_.-]', '_', base_name)
                cover_filename = f"cover_{safe_mxr}_{safe_name}_{uuid.uuid4().hex}.{out_ext}"
                cover_full = os.path.join(UPLOAD_DIR, cover_filename)

                # Записываем новый файл
                with open(cover_full, "wb") as f:
                    f.write(output_buffer.read())

                # После успешной записи - удаляем старый
                if old_cover:
                    try:
                        os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_cover)))
                    except Exception:
                        pass
                
                image.close()

                current_cover = f"/uploads_business/{cover_filename}"
                await cover_image.close()
            except Exception as e:
                logging.error(f"Ошибка при сохранении обложки: {e}")
                raise HTTPException(status_code=500, detail=f"Неверный формат файла обложки: {e}")
        else:
            current_cover = old_cover

        # Обрабатываем новый аватар (avatar_image)
        current_avatar = old_avatar
        if avatar_image and avatar_image.filename:
            try:
                avatar_bytes = await avatar_image.read()
                image = Image.open(io.BytesIO(avatar_bytes))
                image = ImageOps.exif_transpose(image)

                # Ресайз
                if image.width > 1080 or image.height > 1080:
                    image = image.resize((image.width // 4, image.height // 4), RESAMPLE_FILTER)
                elif image.width > 512 or image.height > 512:
                    image = image.resize((image.width // 2, image.height // 2), RESAMPLE_FILTER)

                output_buffer = io.BytesIO()
                orig_ext = os.path.splitext(avatar_image.filename)[1].lower()

                if orig_ext in ('.jpg', '.jpeg'):
                    if image.mode == 'RGBA':
                        image = image.convert('RGB')
                    elif image.mode not in ('RGB',):
                        image = image.convert('RGB')
                    image.save(output_buffer, format='JPEG', quality=95, optimize=True, progressive=True)
                    out_ext = 'jpg'
                elif orig_ext == '.png':
                    if image.mode not in ('RGBA', 'RGB'):
                        image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
                    image.save(output_buffer, format='PNG', optimize=True)
                    out_ext = 'png'
                else:
                    if image.mode not in ('RGBA', 'RGB'):
                        image = image.convert('RGB')
                    image.save(output_buffer, format='WEBP', quality=95, method=6)
                    out_ext = 'webp'

                output_buffer.seek(0)
                base_name = os.path.splitext(os.path.basename(avatar_image.filename))[0]
                safe_name = re.sub(r'[^0-9A-Za-z_.-]', '_', base_name)
                avatar_filename = f"avatar_{safe_mxr}_{safe_name}_{uuid.uuid4().hex}.{out_ext}"
                avatar_full = os.path.join(UPLOAD_DIR, avatar_filename)

                # Записываем новый файл
                with open(avatar_full, "wb") as f:
                    f.write(output_buffer.read())
                
                # После успешной записи - удаляем старый
                if old_avatar:
                    try:
                        os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_avatar)))
                    except Exception:
                        pass
                
                image.close()
                    
                current_avatar = f"/uploads_business/{avatar_filename}"
                await avatar_image.close()
            except Exception as e:
                logging.error(f"Ошибка при сохранении аватара: {e}")
                raise HTTPException(status_code=500, detail=f"Неверный формат файла аватара: {e}")
        else:
            current_avatar = old_avatar

        raw_blocks = data_mixlink.get("blocks")
        blocks = json.loads(raw_blocks) if isinstance(raw_blocks, str) else raw_blocks

        if blocks_order:
            try:
                ids = json.loads(blocks_order)
                mapping = {b["id"]: b for b in blocks}
                new_blocks = []

                # Cначала - в порядке интерфейса
                for idx, bid in enumerate(ids):
                    if bid in mapping:
                        mapping[bid]["order"] = idx
                        new_blocks.append(mapping.pop(bid))

                # Затем «лишние» (новые или такие, что не попали в список)
                for b in mapping.values():
                    b["order"] = len(new_blocks)
                    new_blocks.append(b)
                blocks = new_blocks
            except json.JSONDecodeError:
                pass

        # Обновляем запись в БД
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                SET mxr = $2,
                    mixlink_name = $3,
                    mixlink_description = $4,
                    profile_cover_image = $5,
                    profile_cover_position = $6,
                    profile_avatar_image = $7,
                    blocks = $8,
                    updated_at = NOW()
                WHERE mxr = $1
            """, params = (mxr, new_mxr, new_business_name, new_description, current_cover, new_current_cover_position, current_avatar, json.dumps(blocks)), fetch=False)
            
            return {"url": f"/{new_mxr}"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {e}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {e}")







    @mix_link.post("/mixlink/delete/avatar")
    async def delete_avatar(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user.get("mxr")

        # Получаем старый путь аватара, чтобы удалить файл
        row = await db_conn.execute_query("""
                SELECT profile_avatar_image FROM mxr.mixlink 
                WHERE mxr = $1
            """, (mxr,))
        old_avatar = row[0].get("profile_avatar_image") if row else None
        if old_avatar:
            try:
                os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_avatar)))
            except Exception:
                pass
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET profile_avatar_image = NULL
                WHERE mxr = $1
            """, (mxr,), fetch=False)
            return {"message": "Аватар удалён"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @mix_link.post("/mixlink/delete/cover")
    async def delete_cover(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user.get("mxr")

        # Получаем старый путь обложки, чтобы удалить файл
        row = await db_conn.execute_query("""
                SELECT profile_cover_image FROM mxr.mixlink 
                WHERE mxr = $1
            """, (mxr,))
        old_cover = row[0].get("profile_cover_image") if row else None
        if old_cover:
            try:
                os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_cover)))
            except Exception:
                pass
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET profile_cover_image = NULL
                WHERE mxr = $1
            """, (mxr,), fetch=False)
            return {"message": "Обложка удалена"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
