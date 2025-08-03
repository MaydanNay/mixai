import io
import os
import uuid
import logging
from PIL import Image
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Response, UploadFile, File, Form, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def user_update_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile/edit", response_class=HTMLResponse)
    async def edit_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        is_owner = bool(current_user.get("mxr"))
        is_admin = current_user.get("is_admin")

        manager_fullname = current_user.get("manager_fullname")
        manager_whatsapp = current_user.get("manager_whatsapp")
        manager_telegram = current_user.get("manager_telegram")
        manager_phone = current_user.get("manager_phone") or current_user.get("user_phone")

        return templates.TemplateResponse("user-edit-profile.html", {
            "request": request,
            "username": current_user.get("user_name") or "",
            "mxr": current_user.get("mxr") or "",
            "phone": current_user.get("user_phone") or "",
            "email": current_user.get("user_email") or "",
            "city": current_user.get("user_city") or "",
            "cover_image": current_user.get("user_profile_cover_image") or "",
            "avatar_image": current_user.get("user_profile_avatar_image") or "/common/images/default-avatar.svg",

            "is_owner": is_owner,
            "is_admin": is_admin,
            "is_manager": current_user.get("is_manager"),
            "is_business": current_user.get("is_business"),

            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone
        })

    @user_router.post("/profile/update")
    async def update_user_profile(
        request: Request,
        response: Response,
        username: str = Form(...),
        mxr: str = Form(...),
        phone: str = Form(...),
        email: str = Form(None),
        city: str = Form(None),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        manager_fullname: str = Form(None),
        manager_whatsapp: str = Form(None),
        manager_telegram: str = Form(None),
        manager_phone: str = Form(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        # if mxr.startswith("mxr.kz/"):
        #     mxr = mxr.split("mxr.kz/", 1)[1]

        manager_phone = manager_phone or current_user.get("manager_phone") or current_user.get("user_phone")

        role = "user"
        user_id = current_user.get("user_id")
        logging.info(f"Обновление профиля для user_id: {user_id}")

        # Получение текущих путей изображений
        current_cover = current_user.get("user_profile_cover_image") if current_user.get("user_profile_cover_image") else None
        current_avatar = current_user.get("user_profile_avatar_image") if current_user.get("user_profile_avatar_image") else None

        # Обработка и сохранение обложки с сжатием и конвертацией в WebP
        if cover_image:
            try:
                # Чтение содержимого файла
                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))

                # Если изображение в режиме отличном от RGB, конвертировать
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение превышает 3840×2160, уменьшаем в 6 раза
                if image.width > 3840 or image.height > 2160:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Если разрешение превышает 2560×1440, уменьшаем в 4 раза
                elif image.width > 2560 or image.height > 1440:
                    new_width = image.width // 3
                    new_height = image.height // 3
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Если разрешение превышает 1280x720, уменьшаем в 2 раза
                elif image.width > 1280 or image.height > 720:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Создаём буфер для сохранения изображения в формате WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                # Формируем имя файла с расширением .webp
                cover_image_filename = f"cover_{user_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_image_full = os.path.join(UPLOAD_DIR, cover_image_filename)

                # Записываем результат на диск
                with open(cover_image_full, "wb") as f:
                    f.write(output_buffer.read())
                current_cover = f"/uploads_business/{cover_image_filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении обложки: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении обложки: {str(e)}")

        # Обработка и сохранение аватара с изменением размера до 200x200 и конвертацией в WebP
        if avatar_image:
            try:
                avatar_bytes = await avatar_image.read()
                image = Image.open(io.BytesIO(avatar_bytes))

                # Если изображение в режиме отличном от RGB, конвертировать
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение превышает 1080x1080, уменьшаем в 4 раза
                if image.width > 1080 or image.height > 1080:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Если разрешение превышает 512x512, уменьшаем в 2 раза
                elif image.width > 512 or image.height > 512:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                # Создаём буфер для сохранения изображения в формате WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)
                
                # Формируем имя файла с расширением .webp
                avatar_image_filename = f"avatar_{user_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_image_full = os.path.join(UPLOAD_DIR, avatar_image_filename)
                
                # Записываем результат на диск
                with open(avatar_image_full, "wb") as f:
                    f.write(output_buffer.read())
                current_avatar = f"/uploads_business/{avatar_image_filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Проверка: существует ли другой бизнес с таким же номером телефона
        existing_phone = await db_conn.execute_query("""
            SELECT user_id FROM role.users
            WHERE user_phone = $1 AND user_id != $2;
        """, (phone, user_id))
        if existing_phone:
            logging.error(f"Пользователь с номером {phone} уже существует.")
            raise HTTPException(status_code=400, detail="Бизнес с таким номером уже существует")

        accounts = current_user["accounts"]

        # Генерация токена доступа
        jti = str(uuid.uuid4())
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": accounts
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        try:
            # Отправляем запрос на обновление данных в БД
            await db_conn.execute_query("""
                UPDATE role.users
                SET mxr = $2,
                    user_name = $3,
                    user_phone = $4,
                    user_email = $5,
                    user_city = $6,
                    user_profile_cover_image = $7,
                    user_profile_avatar_image = $8,

                    manager_fullname = $9,
                    manager_whatsapp = $10,
                    manager_telegram = $11,
                    manager_phone = $12,

                    updated_at = NOW()
                WHERE user_id = $1
            """, 
            params = (user_id, mxr, username, phone, email, city, current_cover, current_avatar, 
                manager_fullname, manager_whatsapp, manager_telegram, manager_phone), fetch=False)
            
            # Сохранение куки
            await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
            return JSONResponse(content={"message": "Профиль успешно обновлён"}, headers=response.headers)
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
        
        

    @user_router.post("/delete-avatar")
    async def delete_avatar(request: Request, current_user: dict = Depends(get_current_entity)):
        """Удаляем аватар из БД"""
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        user_id = current_user.get("user_id")

        # Проверяем, существует ли бизнес с таким ID
        result = await db_conn.execute_query("""
            SELECT 1 FROM role.users WHERE user_id = $1
        """, (user_id,))
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        try:
            await db_conn.execute_query("""
                UPDATE role.users
                SET user_profile_avatar_image = NULL
                WHERE user_id = $1
            """, (user_id,), fetch=False)

            return {"message": "Аватар удалён"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @user_router.post("/delete-cover")
    async def delete_cover(request: Request, current_user: dict = Depends(get_current_entity)):
        """Удаляем обложку из БД"""
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        user_id = current_user.get("user_id")        
        
        # Проверяем, существует ли бизнес с таким ID
        result = await db_conn.execute_query("""
            SELECT 1 FROM role.users WHERE user_id = $1
        """, (user_id,))
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        try:
            await db_conn.execute_query("""
                UPDATE role.users
                SET user_profile_cover_image = NULL
                WHERE user_id = $1
            """, (user_id,), fetch=False)

            return {"message": "Обложка удалена"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
