import io
import os
import json
import uuid
import logging
from PIL import Image
from typing import Dict, List, Optional, Any
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.bots.utils.download_images_crm import download_images_combined
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def shop(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink/products")
    async def get_products(
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Читаем поле business_products из БД
        products_list = []
        row = await db_conn.execute_query("""
            SELECT business_products
            FROM managers_and_businesses.businesses
            WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_products") is not None:
            raw = row[0]["business_products"]
            if isinstance(raw, str):
                try:
                    products_list = json.loads(raw)
                except json.JSONDecodeError:
                    products_list = []
            elif isinstance(raw, list):
                products_list = raw
            else:
                products_list = []

        return {"products": products_list}


    # @mix_link.post("/mixlink/products/save")
    # async def save_products(
    #     request: Request,
    #     product_image: UploadFile = File(None),
    #     product_id: Optional[str] = Form(None),
    #     product_name: str = Form(...),
    #     product_price: float = Form(...),
    #     product_quantity: int = Form(...),
    #     product_description: Optional[str] = Form(None),
    #     current_user: dict = Depends(get_current_user_optional)
    # ):
    #     if current_user is None:
    #         raise HTTPException(status_code=401, detail="Неавторизованный")
    #     business_id = current_user.get("business_id")

    #     # 1. Считываем текущее значение business_products из БД
    #     existing_products: List[Dict] = []
    #     row = await db_conn.execute_query("""
    #         SELECT business_products
    #         FROM managers_and_businesses.businesses
    #         WHERE business_id = $1
    #     """, (business_id,))
    #     if row and row[0].get("business_products") is not None:
    #         raw = row[0]["business_products"]
    #         if isinstance(raw, str):
    #             try:
    #                 existing_products = json.loads(raw)
    #             except json.JSONDecodeError:
    #                 existing_products = []
    #         elif isinstance(raw, list):
    #             existing_products = raw
    #         else:
    #             existing_products = []
    #     else:
    #         existing_products = []

    #     # 2. Обработать изображение, если оно пришло
    #     image_path = None
    #     if product_image and product_image.filename:
    #         try:
    #             raw = await product_image.read()
    #             img = Image.open(io.BytesIO(raw)).convert("RGB")
                
    #             # При желании можно ресайзить (пример функции resize_image)
    #             # img = resize_image(img, some_size)

    #             # Преобразуем в WEBP с качеством 50%
    #             output_io = io.BytesIO()
    #             img.save(output_io, format="WEBP", quality=50)
    #             filename = f"product_{business_id}_{uuid.uuid4().hex}.webp"
    #             fullpath = os.path.join(UPLOAD_DIR, filename)
    #             with open(fullpath, "wb") as f:
    #                 f.write(output_io.getvalue())
    #             image_path = f"/uploads_business/{filename}"
    #         except Exception as e:
    #             logging.error(f"Ошибка при сохранении изображения товара: {e}")
    #             raise HTTPException(status_code=500, detail="Ошибка при обработке изображения товара")

    #     if not product_id and image_path is None:
    #         raise HTTPException(status_code=400, detail="Изображение товара обязательно для нового товара")

    #     # 3. Если передан product_id — обновляем существующий товар, иначе — создаём новый
    #     if product_id:
    #         product = next((p for p in existing_products if p.get("id") == product_id), None)
    #         if not product:
    #             raise HTTPException(status_code=404, detail="Товар не найден")

    #         # Обновляем поля (если пришло image_path, перезаписываем, иначе сохраняем старое)
    #         if image_path:
    #             product["image"] = image_path
    #         product["name"] = product_name
    #         product["price"] = product_price
    #         product["quantity"] = product_quantity
    #         product["description"] = product_description or ""
    #     else:
    #         if image_path is None:
    #             raise HTTPException(status_code=400, detail="Изображение товара обязательно для нового товара")
    #         new_product = {
    #             "id": str(uuid.uuid4()),
    #             "name": product_name,
    #             "price": product_price,
    #             "quantity": product_quantity,
    #             "description": product_description or "",
    #             "image": image_path
    #         }
    #         existing_products.append(new_product)

    #     logging.info(f"{existing_products}")

    #     # 4. Сохраняем обновлённый массив back в БД
    #     try:
    #         await db_conn.execute_query("""
    #             UPDATE managers_and_businesses.businesses
    #             SET business_products = $2, updated_at = NOW()
    #             WHERE business_id = $1
    #         """, (business_id, json.dumps(existing_products)), fetch=False)
    #     except Exception as e:
    #         logging.error(f"[save_products] Ошибка при обновлении business_products: {e}")
    #         raise HTTPException(status_code=500, detail="Ошибка при сохранении товара в базе")

    #     # 5. Возвращаем весь актуальный список товаров
    #     return {"products": existing_products}


    @mix_link.post("/mixlink/products/save")
    async def save_products(
        request: Request,
        product_image: UploadFile = File(None),
        product_image_url: Optional[str] = Form(None),
        product_id: Optional[str] = Form(None),
        product_name: str = Form(...),
        product_price: float = Form(...),
        product_quantity: int = Form(...),
        product_description: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # 1. Считываем текущее значение business_products из БД
        existing_products: List[Dict] = []
        row = await db_conn.execute_query("""
            SELECT business_products
            FROM managers_and_businesses.businesses
            WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_products") is not None:
            raw = row[0]["business_products"]
            if isinstance(raw, str):
                try:
                    existing_products = json.loads(raw)
                except json.JSONDecodeError:
                    existing_products = []
            elif isinstance(raw, list):
                existing_products = raw
            else:
                existing_products = []
        else:
            existing_products = []

        # 2. Обработка изображения
        image_path = None
        if product_image and product_image.filename:  # Приоритет загруженного файла
            try:
                raw = await product_image.read()
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                output_io = io.BytesIO()
                img.save(output_io, format="WEBP", quality=50)
                filename = f"product_{business_id}_{uuid.uuid4().hex}.webp"
                fullpath = os.path.join(UPLOAD_DIR, filename)
                with open(fullpath, "wb") as f:
                    f.write(output_io.getvalue())
                image_path = f"/uploads_business/{filename}"
            except Exception as e:
                logging.error(f"Ошибка при сохранении изображения товара: {e}")
                raise HTTPException(status_code=500, detail="Ошибка при обработке изображения товара")
        elif product_image_url:  # Обработка URL изображения
            try:
                # Формируем список изображений для download_images_combined
                image_id = str(uuid.uuid4())  # Уникальный ID изображения
                bouquet_id = product_id if product_id else str(uuid.uuid4())  # Используем product_id или новый ID
                image_list = [(image_id, bouquet_id, product_name, "product", product_image_url)]
                save_folder = "business_profile"
                
                # Загружаем изображение
                public_urls = download_images_combined(image_list, save_folder=save_folder)
                if not public_urls:
                    raise HTTPException(status_code=500, detail="Не удалось загрузить изображение по URL")
                image_path = public_urls[0]  # Берем первый (и единственный) URL
            except Exception as e:
                logging.error(f"Ошибка при загрузке изображения по URL {product_image_url}: {e}")
                raise HTTPException(status_code=500, detail="Ошибка при загрузке изображения по URL")

        # 3. Проверка на наличие изображения для нового товара
        if not product_id and image_path is None:
            raise HTTPException(status_code=400, detail="Изображение товара обязательно для нового товара")

        # 4. Обновление или создание товара
        if product_id:
            product = next((p for p in existing_products if p.get("id") == product_id), None)
            if not product:
                raise HTTPException(status_code=404, detail="Товар не найден")
            if image_path:
                product["image"] = image_path
            product["name"] = product_name
            product["price"] = product_price
            product["quantity"] = product_quantity
            product["description"] = product_description or ""
        else:
            if image_path is None:
                raise HTTPException(status_code=400, detail="Изображение товара обязательно для нового товара")
            new_product = {
                "id": str(uuid.uuid4()),
                "name": product_name,
                "price": product_price,
                "quantity": product_quantity,
                "description": product_description or "",
                "image": image_path
            }
            existing_products.append(new_product)

        logging.info(f"{existing_products}")

        # 5. Сохранение в БД
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_products = $2, updated_at = NOW()
                WHERE business_id = $1
            """, (business_id, json.dumps(existing_products)), fetch=False)
        except Exception as e:
            logging.error(f"[save_products] Ошибка при обновлении business_products: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при сохранении товара в базе")

        return {"products": existing_products}


    @mix_link.delete("/mixlink/products/delete")
    async def delete_product(
        payload: Dict[str, str],
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        product_id = payload.get("product_id")
        if not product_id:
            raise HTTPException(status_code=400, detail="product_id обязателен")

        # 1. Считываем текущий JSON из БД
        existing_products: List[Dict] = []
        row = await db_conn.execute_query("""
            SELECT business_products
            FROM managers_and_businesses.businesses
            WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_products") is not None:
            raw = row[0]["business_products"]
            if isinstance(raw, str):
                try:
                    existing_products = json.loads(raw)
                except json.JSONDecodeError:
                    existing_products = []
            elif isinstance(raw, list):
                existing_products = raw
            else:
                existing_products = []
        else:
            existing_products = []

        # 2. Найти и удалить товар по id
        product_to_delete = next((p for p in existing_products if p.get("id") == product_id), None)
        if not product_to_delete:
            raise HTTPException(status_code=404, detail="Товар не найден")
        existing_products.remove(product_to_delete)

        # 3. Обновляем БД, записываем новый JSON
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_products = $2, updated_at = NOW()
                WHERE business_id = $1
            """, (business_id, json.dumps(existing_products)), fetch=False)
        except Exception as e:
            logging.error(f"[delete_product] Ошибка при обновлении business_products: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при удалении товара")

        # 4. Возвращаем новый список
        return {"products": existing_products}