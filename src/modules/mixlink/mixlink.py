# import io
# import os
# import logging
# from PIL import Image
# from pydantic import BaseModel
# from fastapi.responses import HTMLResponse
# from fastapi.templating import Jinja2Templates
# from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

# from src.database.db_connection import db_conn
# from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# # Папка для сохранения изображений
# UPLOAD_DIR = ".uploads/business_profile"
# os.makedirs(UPLOAD_DIR, exist_ok=True)

# class MixLinkData(BaseModel):
#     title: str
#     description: str
#     avatar: File = None
#     cover: File = None

# def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
#     @mix_link.get("/mixlink", response_class=HTMLResponse)
#     async def get_mix_link(request: Request, current_user: dict = Depends(get_current_user_optional)):
#         try:
#             if current_user:
#                 logging.info(f"=== current_user получен ===")
#                 logging.info(current_user)

#                 return templates.TemplateResponse("basic/html/main.html", {
#                     "request": request,
#                     "mxr": current_user.get("mxr") if current_user.get("mxr") is not None else "mxr.kz/",
#                     "cover_image": current_user.get("business_profile_cover_image") or "",
#                     "avatar_image": current_user.get("business_profile_avatar_image") or ""
#                 })
#         except Exception as e:
#             logging.error(f"Ошибка получения данных из куки: {str(e)}")
#             raise HTTPException(status_code=500, detail=f"Ошибка получения данных из куки: {str(e)}")

#     @mix_link.post("/mixlink/save")
#     async def save_mixlink(
#         mxr: str = Form(...),
#         description: str = Form(...),
#         cover_image: UploadFile = File(None),
#         avatar_image: UploadFile = File(None),
#         current_user: dict = Depends(get_current_user_optional)
#     ):
#         business_id = current_user.get("business_id")
#         logging.info(f"Обновление профиля для business_id: {business_id}")
    
#         # Получение текущих путей изображений
#         current_cover = current_user.get("business_profile_cover_image") if current_user.get("business_profile_cover_image") else None
#         current_avatar = current_user.get("business_profile_avatar_image") if current_user.get("business_profile_avatar_image") else None

#         # Обработка и сохранение обложки с сжатием и конвертацией в WebP
#         if cover_image:
#             try:
#                 if current_cover:
#                     try:
#                         os.remove(os.path.join(UPLOAD_DIR, os.path.basename(current_cover)))
#                     except:
#                         pass

#                 # Чтение содержимого файла
#                 cover_bytes = await cover_image.read()
#                 image = Image.open(io.BytesIO(cover_bytes))

#                 # Если изображение в режиме отличном от RGB, конвертировать
#                 if image.mode != "RGB":
#                     image = image.convert("RGB")

#                 # Если разрешение превышает 3840×2160, уменьшаем в 6 раза
#                 if image.width > 3840 or image.height > 2160:
#                     new_width = image.width // 4
#                     new_height = image.height // 4
#                     image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

#                 # Если разрешение превышает 2560×1440, уменьшаем в 4 раза
#                 elif image.width > 2560 or image.height > 1440:
#                     new_width = image.width // 3
#                     new_height = image.height // 3
#                     image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

#                 # Если разрешение превышает 1280x720, уменьшаем в 2 раза
#                 elif image.width > 1280 or image.height > 720:
#                     new_width = image.width // 2
#                     new_height = image.height // 2
#                     image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

#                 # Создаём буфер для сохранения изображения в формате WebP
#                 output_buffer = io.BytesIO()
#                 image.save(output_buffer, format="WEBP", quality=85, method=6)
#                 output_buffer.seek(0)

#                 # Формируем имя файла с расширением .webp
#                 cover_image_filename = f"cover_{business_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
#                 cover_image_full = os.path.join(UPLOAD_DIR, cover_image_filename)

#                 # Записываем результат на диск
#                 with open(cover_image_full, "wb") as f:
#                     f.write(output_buffer.read())
#                 current_cover = f"/uploads_business/{cover_image_filename}"

#             except Exception as e:
#                 logging.error(f"Ошибка при сохранении обложки: {str(e)}")
#                 raise HTTPException(status_code=500, detail=f"Ошибка при сохранении обложки: {str(e)}")

#         # Обработка и сохранение аватара с изменением размера до 200x200 и конвертацией в WebP
#         if avatar_image:
#             try:

#                 avatar_bytes = await avatar_image.read()
#                 image = Image.open(io.BytesIO(avatar_bytes))

#                 # Если изображение в режиме отличном от RGB, конвертировать
#                 if image.mode != "RGB":
#                     image = image.convert("RGB")

#                 # Если разрешение превышает 1080x1080, уменьшаем в 4 раза
#                 if image.width > 1080 or image.height > 1080:
#                     new_width = image.width // 4
#                     new_height = image.height // 4
#                     image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

#                 # Если разрешение превышает 512x512, уменьшаем в 2 раза
#                 elif image.width > 512 or image.height > 512:
#                     new_width = image.width // 2
#                     new_height = image.height // 2
#                     image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
#                 # Создаём буфер для сохранения изображения в формате WebP
#                 output_buffer = io.BytesIO()
#                 image.save(output_buffer, format="WEBP", quality=85, method=6)
#                 output_buffer.seek(0)
                
#                 # Формируем имя файла с расширением .webp
#                 avatar_image_filename = f"avatar_{business_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
#                 avatar_image_full = os.path.join(UPLOAD_DIR, avatar_image_filename)
                
#                 # Записываем результат на диск
#                 with open(avatar_image_full, "wb") as f:
#                     f.write(output_buffer.read())
#                 current_avatar = f"/uploads_business/{avatar_image_filename}"
#             except Exception as e:
#                 logging.error(f"Ошибка при сохранении аватара: {str(e)}")
#                 raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")
        
#         # Обновление профиля в базе данных
#         query = """
#             UPDATE managers_and_businesses.businesses
#             SET mxr = $2,
#                 business_profile_cover_image = $3,
#                 business_profile_avatar_image = $4,
#                 updated_at = NOW()
#             WHERE business_id = $1
#         """
#         params = (business_id, mxr, current_cover, current_avatar)
        
#         try:
#             # Отправляем запрос на обновление данных в БД
#             await db_conn.execute_query(query, params, fetch=False)

#             await cover_image.close()
#             await avatar_image.close()

#             return {"detail": "OK", "url": f"/{mxr}"}
#         except Exception as e:
#             logging.error(f"Ошибка базы данных: {str(e)}")
#             raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
        
#     @mix_link.post("/mixlink/delete/avatar")
#     async def delete_avatar(current_user: dict = Depends(get_current_user_optional)):
#         business_id = current_user.get("business_id")

#         # Проверяем, существует ли бизнес с таким ID
#         result = await db_conn.execute_query("SELECT 1 FROM managers_and_businesses.businesses WHERE business_id = $1", (business_id,))
#         if not result:
#             raise HTTPException(status_code=404, detail="Профиль не найден")
        
#         # Удаляем аватар из базы данных
#         query = """
#             UPDATE managers_and_businesses.businesses
#             SET business_profile_avatar_image = NULL
#             WHERE business_id = $1
#         """
#         try:
#             await db_conn.execute_query(query, (business_id,), fetch=False)

#             return {"message": "Аватар удалён"}
#         except Exception as e:
#             logging.error(f"Ошибка базы данных: {str(e)}")
#             raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

#     @mix_link.post("/mixlink/delete/cover")
#     async def delete_cover(current_user: dict = Depends(get_current_user_optional)):
#         business_id = current_user.get("business_id")        
        
#         # Проверяем, существует ли бизнес с таким ID
#         result = await db_conn.execute_query("SELECT 1 FROM managers_and_businesses.businesses WHERE business_id = $1", (business_id,))
#         if not result:
#             raise HTTPException(status_code=404, detail="Профиль не найден")
        
#         # Удаляем обложку из базы данных
#         query = """
#             UPDATE managers_and_businesses.businesses
#             SET business_profile_cover_image = NULL
#             WHERE business_id = $1
#         """
#         try:
#             await db_conn.execute_query(query, (business_id,), fetch=False)
#             return {"message": "Обложка удалена"}
#         except Exception as e:
#             logging.error(f"Ошибка базы данных: {str(e)}")
#             raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
        












import io
import os
import logging
from PIL import Image
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")

        try:
            logging.info("=== current_user получен ===")
            logging.info(current_user)
            return templates.TemplateResponse("basic/html/main.html", {
                "request": request,
                "current_user": current_user,
                "mxr": current_user.get("mxr") or "mxr.kz/",
                "cover_image": current_user.get("business_profile_cover_image") or "",
                "avatar_image": current_user.get("business_profile_avatar_image") or ""
            })
        except Exception as e:
            logging.error(f"Ошибка получения данных из куки: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка получения данных из куки: {str(e)}")

    @mix_link.post("/mixlink/save")
    async def save_mixlink(
        mxr: str = Form(...),
        description: str = Form(...),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")

        business_id = current_user.get("business_id")
        logging.info(f"Обновление профиля для business_id: {business_id}")

        # Текущие значения полей из профиля
        current_cover = current_user.get("business_profile_cover_image")
        current_avatar = current_user.get("business_profile_avatar_image")

        # Обработка и сохранение обложки (cover_image)
        if cover_image:
            try:
                # Удаляем старую обложку с диска, если она есть
                if current_cover:
                    try:
                        os.remove(os.path.join(UPLOAD_DIR, os.path.basename(current_cover)))
                    except Exception:
                        pass

                # Чтение содержимого файла
                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))

                # Конвертируем в RGB, если нужно
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение больше 3840×2160, уменьшаем в 4 раза
                if image.width > 3840 or image.height > 2160:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                # Если разрешение больше 2560×1440, уменьшаем в 3 раза
                elif image.width > 2560 or image.height > 1440:
                    new_width = image.width // 3
                    new_height = image.height // 3
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                # Если разрешение больше 1280×720, уменьшаем в 2 раза
                elif image.width > 1280 or image.height > 720:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Сохраняем в WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                cover_image_filename = f"cover_{business_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_image_full = os.path.join(UPLOAD_DIR, cover_image_filename)
                with open(cover_image_full, "wb") as f:
                    f.write(output_buffer.read())

                current_cover = f"/uploads_business/{cover_image_filename}"
                await cover_image.close()
            except Exception as e:
                logging.error(f"Ошибка при сохранении обложки: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении обложки: {str(e)}")

        # Обработка и сохранение аватара (avatar_image)
        if avatar_image:
            try:
                avatar_bytes = await avatar_image.read()
                image = Image.open(io.BytesIO(avatar_bytes))

                # Конвертируем в RGB, если нужно
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Если разрешение больше 1080×1080, уменьшаем в 4 раза
                if image.width > 1080 or image.height > 1080:
                    new_width = image.width // 4
                    new_height = image.height // 4
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                # Если разрешение больше 512×512, уменьшаем в 2 раза
                elif image.width > 512 or image.height > 512:
                    new_width = image.width // 2
                    new_height = image.height // 2
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Сохраняем в WebP
                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                avatar_image_filename = f"avatar_{business_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_image_full = os.path.join(UPLOAD_DIR, avatar_image_filename)
                with open(avatar_image_full, "wb") as f:
                    f.write(output_buffer.read())

                current_avatar = f"/uploads_business/{avatar_image_filename}"
                await avatar_image.close()
            except Exception as e:
                logging.error(f"Ошибка при сохранении аватара: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватара: {str(e)}")

        # Обновляем запись в базе данных
        query = """
            UPDATE managers_and_businesses.businesses
            SET mxr = $2,
                business_profile_cover_image = $3,
                business_profile_avatar_image = $4,
                updated_at = NOW()
            WHERE business_id = $1
        """
        params = (business_id, mxr, current_cover, current_avatar)

        try:
            await db_conn.execute_query(query, params, fetch=False)
            return {"detail": "OK", "url": f"/{mxr}"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @mix_link.post("/mixlink/delete/avatar")
    async def delete_avatar(current_user: dict = Depends(get_current_user_optional)):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")

        business_id = current_user.get("business_id")

        # Получаем старый путь аватара, чтобы удалить файл
        row = await db_conn.execute_query(
            "SELECT business_profile_avatar_image FROM managers_and_businesses.businesses WHERE business_id = $1",
            (business_id,))
        old_avatar = row[0].get("business_profile_avatar_image") if row else None
        if old_avatar:
            try:
                os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_avatar)))
            except Exception:
                pass

        # Обнуляем поле в базе
        query = """
            UPDATE managers_and_businesses.businesses
            SET business_profile_avatar_image = NULL
            WHERE business_id = $1
        """
        try:
            await db_conn.execute_query(query, (business_id,), fetch=False)
            return {"message": "Аватар удалён"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @mix_link.post("/mixlink/delete/cover")
    async def delete_cover(current_user: dict = Depends(get_current_user_optional)):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")

        business_id = current_user.get("business_id")

        # Получаем старый путь обложки, чтобы удалить файл
        row = await db_conn.execute_query(
            "SELECT business_profile_cover_image FROM managers_and_businesses.businesses WHERE business_id = $1",
            (business_id,))
        old_cover = row[0].get("business_profile_cover_image") if row else None
        if old_cover:
            try:
                os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_cover)))
            except Exception:
                pass

        # Обнуляем поле в базе
        query = """
            UPDATE managers_and_businesses.businesses
            SET business_profile_cover_image = NULL
            WHERE business_id = $1
        """
        try:
            await db_conn.execute_query(query, (business_id,), fetch=False)
            return {"message": "Обложка удалена"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
