import io
import os
import json
import uuid
import pytz
import logging
import datetime
from PIL import Image
from typing import Dict, List, Optional
from fastapi.templating import Jinja2Templates
from qdrant_client.models import Filter, FieldCondition, MatchValue, FilterSelector
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.qdrant.ingest import insert_qdrant, qdrant
from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

url_images = os.getenv("URL_IMAGES")
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def shop(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink/products")
    async def get_products(current_user: dict = Depends(get_current_user_optional)):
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
        
        products_list.sort(key=lambda p: p.get("created_at", ""), reverse=True)

        return {"products": products_list}


    @mix_link.post("/mixlink/products/save")
    async def save_products(
        request: Request,
        existing_image_ids: Optional[List[str]] = Form(None),
        product_images: List[UploadFile] = File(None),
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

        # 2. Обработка изображения
        allowed_ext = ('jpg','jpeg','png')
        new_images: List[Dict] = []
        if product_images:
            logging.info(f"Получено изображений: {len(product_images)}")

            for upload in product_images:
                fn = upload.filename.lower()
                if not fn.endswith(allowed_ext):
                    raise HTTPException(
                        status_code=400,
                        detail="Неподдерживаемый формат, допустим jpg/jpeg/png"
                    )
                
                # if not img_file.filename.lower().endswith(tuple(allowed_extensions)):
                    # raise HTTPException(status_code=400, detail="Недопустимый формат изображения, можно jpg', 'jpeg' или 'png'")
                try:
                    raw = await upload.read()
                    img = Image.open(io.BytesIO(raw)).convert("RGB")
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=50)
                    filename = f"product_{business_id}_{uuid.uuid4().hex}.jpg"
                    out_path  = os.path.join(UPLOAD_DIR, filename)
                    with open(out_path , "wb") as f:
                        f.write(buf.getvalue())
                    # image_path = f"/uploads_business/{filename}"
                    # image_url = f"{url_images}/product/{filename}"
                    # images_paths.append({"path": image_path, "url": image_url})
                    new_images.append({
                        "id": str(uuid.uuid4()),
                        "path": f"/uploads_business/{filename}",
                        "url": f"{url_images}/product/{filename}"
                    })
                except Exception as e:
                    logging.error(f"Ошибка при сохранении изображения товара: {e}")
                    raise HTTPException(status_code=500, detail="Ошибка при обработке изображения товара")

        # Проверка на наличие изображения для нового товара
        if not product_id and not new_images:
            raise HTTPException(status_code=400, detail="Изображение товара обязательно для нового товара")

        # Обновление или создание товара
        if product_id:
            product = next((p for p in existing_products if p.get("id") == product_id), None)
            if not product:
                raise HTTPException(status_code=404, detail="Товар не найден")
            
            # сохраняем только выбранные старые
            kept: List[Dict] = []
            for img in product.get("images", []):
                if existing_image_ids and img["id"] in existing_image_ids:
                    kept.append(img)
                else:
                    # удаляем файл
                    fp = os.path.join(UPLOAD_DIR, img["path"].split("/")[-1])
                    if os.path.exists(fp):
                        os.remove(fp)

            # if images_paths:
            #     old_images = product.get("images", [])
            #     keep_images = []
            #     for img in old_images:
            #         if existing_image_ids and img["id"] in existing_image_ids:
            #             keep_images.append(img)

            #         old_path = os.path.join(UPLOAD_DIR, img["path"].split('/')[-1])
            #         if os.path.exists(old_path):
            #             os.remove(old_path)
            #     product["images"] = images_paths

            # объединяем со свежезагруженными
            product["images"] = kept + new_images
            product["name"] = product_name
            product["price"] = product_price
            product["quantity"] = product_quantity
            product["description"] = product_description or ""
        else:
            tz = pytz.timezone('Asia/Almaty')
            created_at = datetime.datetime.now(tz).isoformat()
            new_product = {
                "id": str(uuid.uuid4()),
                "name": product_name,
                "price": product_price,
                "quantity": product_quantity,
                "description": product_description or "",
                "images": new_images,
                "created_at": created_at
            }
            existing_products.append(new_product)

        # logging.info(f"{existing_products}")

        # Сохранение в БД
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_products = $2, updated_at = NOW()
                WHERE business_id = $1
            """, (business_id, json.dumps(existing_products)), fetch=False)
        except Exception as e:
            logging.error(f"[save_products] Ошибка при обновлении business_products: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при сохранении товара в базе")

        # Сохраняем в векторную БД
        records_for_ingest = [
            {"id": p["id"], "text": f"{p['name']} {p.get('description','')}"} 
            for p in existing_products]
        await insert_qdrant(records_for_ingest)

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

        # 2. Найти и удалить товар по id
        product_to_delete = next((p for p in existing_products if p.get("id") == product_id), None)
        if not product_to_delete:
            raise HTTPException(status_code=404, detail="Товар не найден")

        # Удаление изображений при удалении товара
        for img in product_to_delete.get("images", []):
            img_path = os.path.join(UPLOAD_DIR, img["path"].split('/')[-1])
            if os.path.exists(img_path):
                os.remove(img_path)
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

        # 4. Удаляем все векторные фрагменты в Qdrant по фильтру doc_id
        try:
            qdrant.delete(
                collection_name="test",
                points_selector=FilterSelector(
                    filter=Filter(must=[
                        FieldCondition(key="doc_id", match=MatchValue(value=product_id))
                    ])
                ),
                wait=True
            )
            logging.info(f"Deleted vectors for doc_id={product_id} from Qdrant")
        except Exception as e:
            logging.error(f"[delete_product] Ошибка при удалении из Qdrant: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить из векторной БД")

        return {"products": existing_products}