import io
import os
import logging
from PIL import Image
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Response, UploadFile, File, Form, HTTPException, logger

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/manager_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Настройка логирования
logger = logging.getLogger(__name__)

def manager_profile(manager_router: APIRouter, templates):
    @manager_router.get("/logout")
    async def logout(response: Response):
        redirect_response = RedirectResponse(url="/select-role", status_code=302)
        redirect_response.delete_cookie("manager_access_token")
        return redirect_response

    # POST-запрос на обновление профиля
    @manager_router.post("/update-manager-profile")
    async def update_manager_profile(
        username: str = Form(...),
        fullname: str = Form(...),
        phone: str = Form(...),
        email: str = Form(...),
        city: str = Form(...),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        manager_id = str(current_user["manager_id"])
        logger.info(f"Обновление профиля для manager_id: {manager_id}")

        # Получение текущих путей изображений
        current_profile = await db_conn.execute_query(
            "SELECT manager_profile_cover_image, manager_profile_avatar_image FROM managers_and_businesses.managers WHERE manager_id = $1",
            (manager_id,)
        )
        current_cover = current_profile[0]["manager_profile_cover_image"] if current_profile else None
        current_avatar = current_profile[0]["manager_profile_avatar_image"] if current_profile else None

        cover_image = current_cover
        avatar_image = current_avatar

        # Сохранение обложки, если загружена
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
                cover_image_filename = f"cover_{manager_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_image_full = os.path.join(UPLOAD_DIR, cover_image_filename)

                # Записываем результат на диск
                with open(cover_image_full, "wb") as f:
                    f.write(output_buffer.read())
                cover_image = f"/uploads_manager/{cover_image_filename}"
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

                # Если разрешение превышает 512x512, уменьшаем в 3 раза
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
                avatar_image_filename = f"avatar_{manager_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_image_full = os.path.join(UPLOAD_DIR, avatar_image_filename)
                
                # Записываем результат на диск
                with open(avatar_image_full, "wb") as f:
                    f.write(output_buffer.read())
                avatar_image = f"/uploads_manager/{avatar_image_filename}"
            except Exception as e:
                logger.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Обновление профиля в базе данных
        query = """
            UPDATE managers_and_businesses.managers
            SET manager_name = $2,
                full_name = $3,
                manager_phone = $4,
                manager_email = $5,
                manager_city = $6,
                manager_profile_cover_image = $7,
                manager_profile_avatar_image = $8,
                updated_at = NOW()
            WHERE manager_id = $1
        """
        params = (manager_id, username, fullname, phone, email, city, cover_image, avatar_image)

        try:
            await db_conn.execute_query(query, params, fetch=False)
            logger.info(f"Профиль успешно обновлён для manager_id: {manager_id}")
            return {"message": "Профиль успешно обновлён"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.get("/manager-profile-data")
    async def get_manager_profile_data(current_user: dict = Depends(get_current_user_optional)):
        manager_id = str(current_user["manager_id"])
        query = """
            SELECT manager_name, full_name, manager_phone, manager_email, manager_city, manager_profile_cover_image, manager_profile_avatar_image
            FROM managers_and_businesses.managers
            WHERE manager_id = $1
        """
        try:
            result = await db_conn.execute_query(query, (manager_id,))
            if result:
                return result[0]
            return {
                "manager_name": "",
                "full_name": "",
                "manager_phone": "",
                "manager_email": "",
                "manager_city": "",
                "cover_image": None,
                "avatar_image": None
            }
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.get("/manager-profile", response_class=HTMLResponse)
    async def manager_profile(request: Request, current_user: dict = Depends(get_current_user_optional)):
        manager_id = str(current_user["manager_id"])
        query = """
            SELECT manager_name, full_name, manager_phone, manager_email, manager_city, cover_image, avatar_image
            FROM managers_and_businesses.managers
            WHERE manager_id = $1
        """
        try:
            result = await db_conn.execute_query(query, (manager_id,))
            if result:
                profile = result[0]
                return templates.TemplateResponse("manager-profile.html", {
                    "request": request,
                    "username": profile['manager_name'] if profile['manager_name'] is not None else "Укажите ваше имя",
                    "fullname": profile['full_name'] if profile['full_name'] is not None else "Укажите ваше ФИО",
                    "phone": profile['manager_phone'] if profile['manager_phone'] is not None else "Укажите ваш номер телефона",
                    "email": profile['manager_email'] if profile['manager_email'] is not None else "Укажите вашу почту",
                    "city": profile['manager_city'] if profile['manager_city'] is not None else "Укажите ваш город",
                    "cover_image": profile['cover_image'] if profile['cover_image'] is not None else "cover_image",
                    "avatar_image": profile['avatar_image']
                })
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.post("/manager-delete-avatar")
    async def delete_avatar(current_user: dict = Depends(get_current_user_optional)):
        manager_id = str(current_user["manager_id"])
        result = await db_conn.execute_query(
            "SELECT 1 FROM managers_and_businesses.managers WHERE manager_id = $1",
            (manager_id,)
        )
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        query = """
            UPDATE managers_and_businesses.managers
            SET avatar_image = NULL
            WHERE manager_id = $1
        """
        try:
            await db_conn.execute_query(query, (manager_id,), fetch=False)
            logger.info(f"Аватар удалён для manager_id: {manager_id}")
            return {"message": "Аватар удалён"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.post("/manager-delete-cover")
    async def delete_cover(current_user: dict = Depends(get_current_user_optional)):
        manager_id = str(current_user["manager_id"])
        result = await db_conn.execute_query(
            "SELECT 1 FROM managers_and_businesses.managers WHERE manager_id = $1",
            (manager_id,)
        )
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        query = """
            UPDATE managers_and_businesses.managers
            SET manager_profile_cover_image = NULL
            WHERE manager_id = $1
        """
        try:
            await db_conn.execute_query(query, (manager_id,), fetch=False)
            logger.info(f"Обложка удалена для manager_id: {manager_id}")
            return {"message": "Обложка удалена"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.get("/manager-edit-profile", response_class=HTMLResponse)
    async def edit_business_profile(request: Request):
        return templates.TemplateResponse("manager-edit-profile.html", {"request": request})