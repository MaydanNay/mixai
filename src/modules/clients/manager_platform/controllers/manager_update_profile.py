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
UPLOAD_DIR = ".uploads/manager"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def manager_update_profile(manager_router: APIRouter, templates: Jinja2Templates):
    @manager_router.get("/manager-edit-profile", response_class=HTMLResponse)
    async def edit_business_profile(request: Request):
        return templates.TemplateResponse("manager-edit-profile.html", {"request": request})
    
    @manager_router.post("/update-manager-profile")
    async def update_manager_profile(
        request: Request,
        response: Response,
        username: str = Form(...),
        fullname: str = Form(...),
        phone: str = Form(...),
        email: str = Form(...),
        city: str = Form(...),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)

        role = current_user.get("role")
        mxr = current_user.get("mxr")
        manager_id = str(current_user["manager_id"])
        logging.info(f"Обновление профиля для manager_id: {manager_id}")

        # Получение текущих путей изображений
        current_profile = await db_conn.execute_query("""
            SELECT manager_profile_cover_image, manager_profile_avatar_image FROM role.managers WHERE manager_id = $1
        """, (manager_id,))
        cover_image = current_profile[0]["manager_profile_cover_image"] if current_profile else None
        avatar_image = current_profile[0]["manager_profile_avatar_image"] if current_profile else None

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
                logging.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Проверка: существует ли другой бизнес с таким же номером телефона
        existing_phone = await db_conn.execute_query("""
            SELECT manager_id FROM role.managers
            WHERE manager_phone = $1 AND manager_id != $2;
        """, (phone, manager_id))
        if existing_phone:
            raise HTTPException(status_code=400, detail="Бизнес с таким номером уже существует")
        
        # Генерация токена доступа
        jti = str(uuid.uuid4())
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": "user",
            "accounts": {
                "user": None,
                "business": None,
                "manager": manager_id,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Обновление профиля в базе данных
        try:
            await db_conn.execute_query("""
                UPDATE role.managers
                SET mxr = $2
                    manager_name = $3,
                    full_name = $4,
                    manager_phone = $5,
                    manager_email = $6,
                    manager_city = $7,
                    manager_profile_cover_image = $8,
                    manager_profile_avatar_image = $9,
                    updated_at = NOW()
                WHERE manager_id = $1
            """, params = (manager_id, mxr, username, fullname, phone, email, city, cover_image, avatar_image), fetch=False)
            logging.info(f"Профиль успешно обновлён для manager_id: {manager_id}")

            # Сохранение куки
            await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token})

            return JSONResponse(content={"message": "Профиль успешно обновлён"}, headers=response.headers)
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
        

    @manager_router.post("/manager-delete-avatar")
    async def delete_avatar(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)

        manager_id = str(current_user["manager_id"])
        result = await db_conn.execute_query("""
            SELECT 1 FROM role.managers WHERE manager_id = $1
        """, (manager_id,))
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        try:
            await db_conn.execute_query("""
                UPDATE role.managers
                SET avatar_image = NULL
                WHERE manager_id = $1
            """, (manager_id,), fetch=False)
            logging.info(f"Аватар удалён для manager_id: {manager_id}")

            return {"message": "Аватар удалён"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.post("/manager-delete-cover")
    async def delete_cover(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)

        manager_id = str(current_user["manager_id"])
        result = await db_conn.execute_query("""
            SELECT 1 FROM role.managers WHERE manager_id = $1
        """, (manager_id,))
        if not result:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        
        try:
            await db_conn.execute_query("""
                UPDATE role.managers
                SET manager_profile_cover_image = NULL
                WHERE manager_id = $1
            """, (manager_id,), fetch=False)
            logging.info(f"Обложка удалена для manager_id: {manager_id}")
            
            return {"message": "Обложка удалена"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")