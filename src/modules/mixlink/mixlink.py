import io
import os
import json
import logging
from PIL import Image
from typing import Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_users.utils.auth_verification import get_current_user, get_optional_user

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
    async def get_mix_link(request: Request, current_user: dict = Depends(get_current_user)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)
        
        user_id = current_user.get("user_id")
        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE user_id = $1
        """, (user_id,))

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

        try:
            return templates.TemplateResponse("basic/html/main.html", {
                "request": request,
                "current_user": current_user,
                "mxr": data_mixlink.get("mxr"),
                "business_name": data_mixlink.get("mixlink_name") or current_user.get("user_name"),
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




    @mix_link.get("/mxr", response_class=HTMLResponse)
    async def _get_mxr(request: Request, current_user: dict = Depends(get_optional_user)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)
        
        mxr = current_user.get("mxr")
        if not mxr:
            return RedirectResponse(url="/login", status_code=303)
            
        return RedirectResponse(url=f"/{mxr}", status_code=303)

    @mix_link.get("/{mxr}", response_class=HTMLResponse)
    async def get_public_mxr(request: Request, mxr: str, current_user: dict = Depends(get_current_user)):

        # Находим в БД данные, у которой mxr = переданное в URL
        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Страница не найдена")
        
        data_mixlink = row[0]
    
        # Распарсим ссылки и блоки из JSON-строк
        existing_links = []
        if data_mixlink.get("links"):
            try:
                existing_links = json.loads(data_mixlink["links"])
            except:
                existing_links = []

        # Добавим иконки к ссылкам
        for link in existing_links:
            if isinstance(link, dict) and link.get("url"):
                link["icon"] = get_platform_icon(link["url"])

        # Распарсим список продуктов
        products = []
        if data_mixlink.get("products"):
            try:
                products = json.loads(data_mixlink["products"])
                products.sort(key=lambda p: p.get("created_at", ""), reverse=True)
            except:
                products = []

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            owner_mxr = current_user.get("mxr")
            if owner_mxr and owner_mxr == mxr:
                is_owner = True

        all_blocks = []
        if data_mixlink.get("blocks"):
            try:
                all_blocks = json.loads(data_mixlink["blocks"])
                all_blocks = sorted(all_blocks, key=lambda b: b.get("order", 0))
            except:
                all_blocks = []

        return templates.TemplateResponse("basic/html/public-owner.html", {
            "request": request,
            "role": current_user.get("role"),
            "mxr": mxr,
            "business_name": data_mixlink.get("mixlink_name") or current_user.get("user_name"),
            "description": data_mixlink.get("mixlink_description") or "",
            "cover_image": data_mixlink.get("profile_cover_image") or None,
            "cover_bg_position": data_mixlink.get("profile_cover_position"),
            "avatar_image": data_mixlink.get("profile_avatar_image") or None,
            "links": existing_links,
            "blocks": all_blocks,
            "products": products,
            "is_owner": is_owner
        })

    
    @mix_link.post("/mixlink/save")
    async def save_mixlink(
        mxr: Optional[str] = Form(None),
        business_name: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        blocks_order: Optional[str] = Form(None),
        cover_bg_position: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_user)
    ):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)
        
        user_id = current_user.get("user_id")
        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE user_id = $1
        """, (user_id,))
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

        # Обрабатываем новую обложку (cover_image)
        current_cover = old_cover
        if cover_image and cover_image.filename:
            try:
                if old_cover:
                    try:
                        os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_cover)))
                    except Exception:
                        pass

                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Ресайз
                if image.width > 3840 or image.height > 2160:
                    image = image.resize((image.width // 4, image.height // 4), Image.Resampling.LANCZOS)
                elif image.width > 2560 or image.height > 1440:
                    image = image.resize((image.width // 3, image.height // 3), Image.Resampling.LANCZOS)
                elif image.width > 1280 or image.height > 720:
                    image = image.resize((image.width // 2, image.height // 2), Image.Resampling.LANCZOS)

                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                cover_filename = f"cover_{user_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_full = os.path.join(UPLOAD_DIR, cover_filename)
                with open(cover_full, "wb") as f:
                    f.write(output_buffer.read())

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
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Ресайз
                if image.width > 1080 or image.height > 1080:
                    image = image.resize((image.width // 4, image.height // 4), Image.Resampling.LANCZOS)
                elif image.width > 512 or image.height > 512:
                    image = image.resize((image.width // 2, image.height // 2), Image.Resampling.LANCZOS)

                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                avatar_filename = f"avatar_{user_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_full = os.path.join(UPLOAD_DIR, avatar_filename)
                with open(avatar_full, "wb") as f:
                    f.write(output_buffer.read())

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

                # Cначала — в порядке интерфейса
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
                WHERE user_id = $1
            """, params = (user_id, new_mxr, new_business_name, new_description, current_cover, new_current_cover_position, current_avatar, json.dumps(blocks)), fetch=False)
            
            return {"url": f"/{new_mxr}"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {e}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {e}")







    @mix_link.post("/mixlink/delete/avatar")
    async def delete_avatar(current_user: dict = Depends(get_current_user)):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        user_id = current_user.get("user_id")

        # Получаем старый путь аватара, чтобы удалить файл
        row = await db_conn.execute_query("""
                SELECT profile_avatar_image FROM mxr.mixlink WHERE user_id = $1
            """, (user_id,))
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
                WHERE user_id = $1
            """, (user_id,), fetch=False)
            return {"message": "Аватар удалён"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @mix_link.post("/mixlink/delete/cover")
    async def delete_cover(current_user: dict = Depends(get_current_user)):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        user_id = current_user.get("user_id")

        # Получаем старый путь обложки, чтобы удалить файл
        row = await db_conn.execute_query("""
                SELECT profile_cover_image FROM mxr.mixlink WHERE user_id = $1
            """, (user_id,))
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
                WHERE user_id = $1
            """, (user_id,), fetch=False)
            return {"message": "Обложка удалена"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
