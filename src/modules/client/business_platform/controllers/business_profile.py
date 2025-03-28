import os
import shutil
import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Response, UploadFile, File, Form, HTTPException, logger

from src.database.db_connection import db_conn
from src.modules.client.business_platform.controllers.models_profile import BusinessProfileForm
from src.modules.auth.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads"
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
        business_name: str = Form(...),
        full_name: str = Form(...),
        phone_number: str = Form(...),
        email: str = Form(...),
        city: str = Form(...),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        user_id = current_user["id"]
        logger.info(f"Обновление профиля для user_id: {user_id}")

        # # Валидация данных с помощью Pydantic
        # try:
        #     form = BusinessProfileForm(
        #         business_name=business_name,
        #         full_name=full_name,
        #         phone_number=phone_number,
        #         email=email,
        #         city=city
        #     )
        # except ValueError as e:
        #     raise HTTPException(status_code=400, detail=str(e))

        # Получение текущих путей изображений
        current_profile = await db_conn.execute_query(
            "SELECT cover_image_path, avatar_image_path FROM managers_and_businesses.business_profiles WHERE user_id = $1",
            (user_id,)
        )
        current_cover = current_profile[0]["cover_image_path"] if current_profile else None
        current_avatar = current_profile[0]["avatar_image_path"] if current_profile else None

        cover_image_path = current_cover
        avatar_image_path = current_avatar

        # Сохранение обложки, если загружена
        if cover_image:
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            cover_image_filename = f"cover_{user_id}_{cover_image.filename}"
            cover_image_path = os.path.join(UPLOAD_DIR, cover_image_filename)
            try:
                with open(cover_image_path, "wb") as buffer:
                    shutil.copyfileobj(cover_image.file, buffer)
                cover_image_path = f"/uploads/{cover_image_filename}"
            except Exception as e:
                logger.error(f"Ошибка при сохранении обложки: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении обложки: {str(e)}")

        # Сохранение аватара, если загружен
        if avatar_image:
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            avatar_image_filename = f"avatar_{user_id}_{avatar_image.filename}"
            avatar_image_path = os.path.join(UPLOAD_DIR, avatar_image_filename)
            try:
                with open(avatar_image_path, "wb") as buffer:
                    shutil.copyfileobj(avatar_image.file, buffer)
                avatar_image_path = f"/uploads/{avatar_image_filename}"
            except Exception as e:
                logger.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Обновление профиля в базе данных
        query = """
            INSERT INTO managers_and_businesses.business_profiles 
            (user_id, business_name, full_name, phone_number, email, city, cover_image_path, avatar_image_path, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW())
            ON CONFLICT (user_id) 
            DO UPDATE SET 
                business_name = EXCLUDED.business_name,
                full_name = EXCLUDED.full_name,
                phone_number = EXCLUDED.phone_number,
                email = EXCLUDED.email,
                city = EXCLUDED.city,
                cover_image_path = EXCLUDED.cover_image_path,
                avatar_image_path = EXCLUDED.avatar_image_path,
                updated_at = NOW()
        """
        # params = (user_id, form.business_name, form.full_name, form.phone_number, form.email, form.city, cover_image_path, avatar_image_path)
        params = (user_id, business_name, full_name, phone_number, email, city, cover_image_path, avatar_image_path)

        try:
            await db_conn.execute_query(query, params, fetch=False)
            logger.info(f"Профиль успешно обновлён для user_id: {user_id}")
            return {"message": "Профиль успешно обновлён"}
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.get("/business-profile-data")
    async def get_business_profile_data(current_user: dict = Depends(get_current_user_optional)):
        user_id = current_user["id"]
        query = """
            SELECT business_name, full_name, phone_number, email, city, cover_image_path, avatar_image_path
            FROM managers_and_businesses.business_profiles
            WHERE user_id = $1
        """
        try:
            result = await db_conn.execute_query(query, (user_id,))
            if result:
                return result[0]
            return {
                "business_name": "",
                "full_name": "",
                "phone_number": "",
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
        user_id = current_user["id"]
        query = """
            SELECT business_name, full_name, phone_number, email, city, cover_image_path, avatar_image_path
            FROM managers_and_businesses.business_profiles
            WHERE user_id = $1
        """
        try:
            result = await db_conn.execute_query(query, (user_id,))
            if result:
                profile = result[0]
                return templates.TemplateResponse("business-profile.html", {
                    "request": request,
                    "business_name": profile['business_name'],
                    "full_name": profile['full_name'],
                    "phone_number": profile['phone_number'],
                    "email": profile['email'],
                    "city": profile['city'],
                    "cover_image_path": profile['cover_image_path'],
                    "avatar_image_path": profile['avatar_image_path']
                })
            return templates.TemplateResponse("business-profile.html", {
                "request": request,
                "business_name": "Название бизнеса",
                "full_name": "Найманов Майдан",
                "phone_number": "+77024383624",
                "email": "themixreality.com@gmail.com",
                "city": "Алмата",
                "cover_image_path": None,
                "avatar_image_path": None
            })
        except Exception as e:
            logger.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @business_router.post("/business-delete-avatar")
    async def delete_avatar(current_user: dict = Depends(get_current_user_optional)):
        user_id = current_user["id"]
        result = await db_conn.execute_query(
            "SELECT 1 FROM managers_and_businesses.business_profiles WHERE user_id = $1",
            (user_id,)
        )
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        query = """
            UPDATE managers_and_businesses.business_profiles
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
        user_id = current_user["id"]
        result = await db_conn.execute_query(
            "SELECT 1 FROM managers_and_businesses.business_profiles WHERE user_id = $1",
            (user_id,)
        )
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        query = """
            UPDATE managers_and_businesses.business_profiles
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