# src/modules/clients/business_platform/controllers/business_update_profile.py

import io
import os
import uuid
import logging
import aiofiles
from PIL import Image
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Response, UploadFile, File, Form, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, revoke_refresh_token

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def business_update_profile(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/profile/edit", response_class=HTMLResponse)
    async def edit_business_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        return templates.TemplateResponse("edit-business-profile.html", {
            "request": request,
            "business_name": current_user.get("business_name") or "",
            "mxr": current_user.get("mxr"),
            "business_niche": current_user.get("business_niche"),
            "business_phone": current_user.get("business_phone") or "",
            "business_email": current_user.get("business_email") or "",
            "business_city": current_user.get("business_city") or "",
            "business_owner_name": current_user.get("business_owner_name") or "",
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or "/common/images/default-avatar.svg",
            "is_owner": bool(current_user.get("mxr")),
        })

    @business_router.post("/business/profile/update")
    async def update_business_profile(
        request: Request,
        business_name: str = Form(...),
        mxr: str = Form(...),
        business_owner_name: str = Form(...),
        business_phone: str = Form(...),
        business_niche: str = Form(...),
        business_email: str = Form(...),
        business_city: str = Form(...),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        role = "business"
        manager_id = current_user.get("manager_id")
        business_id = current_user.get("business_id")
        logging.info(f"Обновление профиля для business_id: {business_id}")

        # Обработка и сохранение обложки с сжатием и конвертацией в WebP
        current_cover = current_user.get("business_profile_cover_image") if current_user.get("business_profile_cover_image") else None
        if cover_image:
            try:
                # Чтение содержимого файла
                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))

                # Если изображение в режиме отличном от RGB, конвертировать
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение превышает - уменьшаем
                if image.width > 3840 or image.height > 2160:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                elif image.width > 2560 or image.height > 1440:
                    new_width = image.width // 3
                    new_height = image.height // 3
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                elif image.width > 1280 or image.height > 720:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Создаём буфер для сохранения изображения в формате WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                # Формируем имя файла с расширением .webp
                cover_image_filename = f"cover_{business_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_image_full = os.path.join(UPLOAD_DIR, cover_image_filename)

                # Записываем результат на диск
                async with aiofiles.open(cover_image_full, "wb") as f:
                    await f.write(output_buffer.read())

                current_cover = f"/uploads_business/{cover_image_filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении обложки: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении обложки: {str(e)}")

        # Обработка и сохранение аватара с изменением размера до 200x200 и конвертацией в WebP
        current_avatar = current_user.get("business_profile_avatar_image") if current_user.get("business_profile_avatar_image") else None
        if avatar_image:
            try:
                avatar_bytes = await avatar_image.read()
                image = Image.open(io.BytesIO(avatar_bytes))

                # Если изображение в режиме отличном от RGB, конвертировать
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение превышает - уменьшаем
                if image.width > 1080 or image.height > 1080:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                elif image.width > 512 or image.height > 512:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                # Создаём буфер для сохранения изображения в формате WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)
                
                # Формируем имя файла с расширением .webp
                avatar_image_filename = f"avatar_{business_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_image_full = os.path.join(UPLOAD_DIR, avatar_image_filename)
                
                # Записываем результат на диск
                async with aiofiles.open(avatar_image_full, "wb") as f:
                    await f.write(output_buffer.read())

                current_avatar = f"/uploads_business/{avatar_image_filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Проверка: существует ли другой бизнес с таким же номером телефона
        if await db_conn.execute_query("""
            SELECT 1 FROM role.businesses
            WHERE business_phone = $1 AND business_id != $2;
        """, (business_phone, business_id)):
            raise HTTPException(status_code=400, detail="Бизнес с таким номером уже существует")
        
        accounts = current_user["accounts"]

        # # Генерация токена доступа
        # jti = str(uuid.uuid4())
        # token_data = {
        #     "phone": phone,
        #     "mxr": mxr,
        #     "jti": jti,
        #     "active_role": role,
        #     "accounts": accounts
        # }
        # access_token = create_access_token(token_data)
        # refresh_token = create_refresh_token(token_data)

        # Проверяем свободен ли ник
        if await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink
            WHERE mxr = $1 AND owner_id != $2
        """, (mxr, business_id)):
            raise HTTPException(status_code=400, detail="Такой ник уже занят")


        try:
            pool = await db_conn.init_db_pool()
            async with pool.acquire() as conn:
                async with conn.transaction():
                    await db_conn.execute_query("""
                        UPDATE role.businesses
                            SET mxr = $2,
                                business_name = $3,
                                business_niche = $4,
                                business_phone = $5,
                                business_email = $6,
                                business_city = $7,
                                business_owner_name = $8,
                                business_profile_cover_image = $9,
                                business_profile_avatar_image = $10,
                                updated_at = NOW()
                        WHERE business_id = $1
                    """, params = (business_id, mxr, business_name, business_niche, business_phone, 
                        business_email, business_city, business_owner_name, current_cover, current_avatar), fetch=False)
                    
                    # Обновляем ник mixlink
                    await db_conn.execute_query("""
                        UPDATE mxr.mixlink
                            SET mxr = $2, 
                                role = $3
                        WHERE owner_id = $1
                    """, (business_id, mxr, role), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/business/register", status_code=303)

        # Сохранение куки
        # await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return JSONResponse(content={"message": "Профиль успешно обновлён"})
        
        
    @business_router.post("/business-delete-avatar")
    async def delete_avatar(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = current_user.get("business_id")

        # Проверяем, существует ли бизнес с таким ID
        if not await db_conn.execute_query("""
            SELECT 1 FROM role.businesses 
            WHERE business_id = $1
        """, (business_id,)):
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        try:
            await db_conn.execute_query("""
                UPDATE role.businesses
                    SET business_profile_avatar_image = NULL
                WHERE business_id = $1
            """, (business_id,), fetch=False)

            return {"message": "Аватар удалён"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.post("/business-delete-cover")
    async def delete_cover(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = current_user.get("business_id")        
        
        # Проверяем, существует ли бизнес с таким ID
        if not await db_conn.execute_query("""
            SELECT 1 FROM role.businesses 
            WHERE business_id = $1
        """, (business_id,)):
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        try:
            await db_conn.execute_query("""
                UPDATE role.businesses
                    SET business_profile_cover_image = NULL
                WHERE business_id = $1
            """, (business_id,), fetch=False)
            
            return {"message": "Обложка удалена"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
