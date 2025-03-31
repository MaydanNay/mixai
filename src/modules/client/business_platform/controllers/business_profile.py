import io
import os
import shutil
import logging
from PIL import Image
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Response, UploadFile, File, Form, HTTPException

from src.database.db_connection import db_conn
from src.modules.client.business_platform.controllers.models_profile import BusinessProfileForm
from src.modules.auth.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".temp/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Настройка логирования
logger = logging.getLogger(__name__)

def business_profile(business_router: APIRouter, templates):

    # GET-логаут 
    @business_router.get("/logout")
    async def logout(response: Response):
        redirect_response = RedirectResponse(url="/select-role", status_code=302)
        redirect_response.delete_cookie("access_token")
        return redirect_response
    
    # POST-запрос на обновление профиля
    @business_router.post("/update-business-profile")
    async def update_business_profile(
        username: str = Form(...),
        full_name: str = Form(...),
        phone: str = Form(...),
        email: str = Form(...),
        city: str = Form(...),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        user_id = str(current_user["id"])
        logger.info(f"Обновление профиля для user_id: {user_id}")

        # Получение текущих путей изображений
        current_profile = await db_conn.execute_query(
            "SELECT cover_image_path, avatar_image_path FROM managers_and_businesses.businesses WHERE user_id = $1",
            (user_id,)
        )
        current_cover = current_profile[0]["cover_image_path"] if current_profile else None
        current_avatar = current_profile[0]["avatar_image_path"] if current_profile else None

        cover_image_path = current_cover
        avatar_image_path = current_avatar

        # Обработка и сохранение обложки с сжатием и конвертацией в WebP
        if cover_image:
            try:
                # Чтение содержимого файла
                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))

                # Если изображение в режиме отличном от RGB, конвертировать
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение превышает 1280x720, уменьшаем в 2 раза
                if image.width > 1280 or image.height > 720:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Если разрешение превышает 2560×1440, уменьшаем в 4 раза
                elif image.width > 2560 or image.height > 1440:
                    new_width = image.width // 3
                    new_height = image.height // 3
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Если разрешение превышает 3840×2160, уменьшаем в 6 раза
                elif image.width > 3840 or image.height > 2160:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Создаём буфер для сохранения изображения в формате WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                # Формируем имя файла с расширением .webp
                cover_image_filename = f"cover_{user_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_image_full_path = os.path.join(UPLOAD_DIR, cover_image_filename)

                # Записываем результат на диск
                with open(cover_image_full_path, "wb") as f:
                    f.write(output_buffer.read())
                cover_image_path = f"/uploads/{cover_image_filename}"
            except Exception as e:
                logger.error(f"Ошибка при сохранении обложки: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении обложки: {str(e)}")

        # Обработка и сохранение аватара с изменением размера до 200x200 и конвертацией в WebP
        if avatar_image:
            try:
                avatar_bytes = await avatar_image.read()
                image = Image.open(io.BytesIO(avatar_bytes))

                # Если изображение в режиме отличном от RGB, конвертировать
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение превышает 512x512, уменьшаем в 2 раза
                if image.width > 512 or image.height > 512:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                # Если разрешение превышает 1080x1080, уменьшаем в 4 раза
                elif image.width > 1080 or image.height > 1080:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                # Создаём буфер для сохранения изображения в формате WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)
                
                # Формируем имя файла с расширением .webp
                avatar_image_filename = f"avatar_{user_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_image_full_path = os.path.join(UPLOAD_DIR, avatar_image_filename)
                
                # Записываем результат на диск
                with open(avatar_image_full_path, "wb") as f:
                    f.write(output_buffer.read())
                avatar_image_path = f"/uploads/{avatar_image_filename}"
            except Exception as e:
                logger.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Обновление профиля в базе данных
        query = """
            INSERT INTO managers_and_businesses.businesses
            (user_id, username, full_name, phone, email, city, cover_image_path, avatar_image_path, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW())
            ON CONFLICT (user_id) 
            DO UPDATE SET 
                username = EXCLUDED.username,
                full_name = EXCLUDED.full_name,
                phone = EXCLUDED.phone,
                email = EXCLUDED.email,
                city = EXCLUDED.city,
                cover_image_path = EXCLUDED.cover_image_path,
                avatar_image_path = EXCLUDED.avatar_image_path,
                updated_at = NOW()
        """
        params = (user_id, username, full_name, phone, email, city, cover_image_path, avatar_image_path)

        try:
            await db_conn.execute_query(query, params, fetch=False)
            logger.info(f"Профиль успешно обновлён для user_id: {user_id}")
            return {"message": "Профиль успешно обновлён"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.get("/business-profile-data")
    async def get_business_profile_data(current_user: dict = Depends(get_current_user_optional)):
        user_id = str(current_user["id"])
        query = """
            SELECT username, full_name, phone, email, city, cover_image_path, avatar_image_path
            FROM managers_and_businesses.businesses
            WHERE user_id = $1
        """
        try:
            result = await db_conn.execute_query(query, (user_id,))
            if result:
                return result[0]
            return {
                "username": "",
                "full_name": "",
                "phone": "",
                "email": "",
                "city": "",
                "cover_image_path": None,
                "avatar_image_path": None
            }
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.get("/business-profile", response_class=HTMLResponse)
    async def business_profile(request: Request, current_user: dict = Depends(get_current_user_optional)):
        user_id = str(current_user["id"])
        query = """
            SELECT username, full_name, phone, email, city, cover_image_path, avatar_image_path
            FROM managers_and_businesses.businesses
            WHERE user_id = $1
        """
        try:
            result = await db_conn.execute_query(query, (user_id,))
            if result:
                profile = result[0]
                return templates.TemplateResponse("business-profile.html", {
                    "request": request,
                    "username": profile['username'],
                    "full_name": profile['full_name'],
                    "phone": profile['phone'],
                    "email": profile['email'],
                    "city": profile['city'],
                    "cover_image_path": profile['cover_image_path'],
                    "avatar_image_path": profile['avatar_image_path']
                })
            else:
                return templates.TemplateResponse("business-profile.html", {
                    "request": request,
                    "username": "Название бизнеса",
                    "full_name": "Ваше ФИО",
                    "phone": "Ваш номер",
                    "email": "Ваша почта",
                    "city": "Ваш город",
                    "cover_image_path": None,
                    "avatar_image_path": None
                })
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.post("/business-delete-avatar")
    async def delete_avatar(current_user: dict = Depends(get_current_user_optional)):
        user_id = str(current_user["id"])
        result = await db_conn.execute_query(
            "SELECT 1 FROM managers_and_businesses.businesses WHERE user_id = $1",
            (user_id,)
        )
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        query = """
            UPDATE managers_and_businesses.businesses
            SET avatar_image_path = NULL
            WHERE user_id = $1
        """
        try:
            await db_conn.execute_query(query, (user_id,), fetch=False)
            logger.info(f"Аватар удалён для user_id: {user_id}")
            return {"message": "Аватар удалён"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.post("/business-delete-cover")
    async def delete_cover(current_user: dict = Depends(get_current_user_optional)):
        user_id = str(current_user["id"])
        result = await db_conn.execute_query(
            "SELECT 1 FROM managers_and_businesses.businesses WHERE user_id = $1",
            (user_id,)
        )
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        query = """
            UPDATE managers_and_businesses.businesses
            SET cover_image_path = NULL
            WHERE user_id = $1
        """
        try:
            await db_conn.execute_query(query, (user_id,), fetch=False)
            logger.info(f"Обложка удалена для user_id: {user_id}")
            return {"message": "Обложка удалена"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.get("/edit-business-profile", response_class=HTMLResponse)
    async def edit_business_profile(request: Request):
        return templates.TemplateResponse("edit-business-profile.html", {"request": request})
