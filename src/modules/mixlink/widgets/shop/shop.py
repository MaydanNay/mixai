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
from fastapi import APIRouter, Body, File, Form, Request, HTTPException, UploadFile, Depends

from src.qdrant.ingest import insert_qdrant, qdrant
from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

url_images = os.getenv("URL_IMAGES")
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)

async def load_products(business_id: str) -> List[Dict]:
    row = await db_conn.execute_query("""
        SELECT business_products FROM managers_and_businesses.businesses WHERE business_id = $1
    """, (business_id,))
    raw = (row[0] if row else {}).get("business_products")
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logging.warning(f"Invalid JSON for business_products of {business_id}")
            return []
    if isinstance(raw, list):
        return raw
    return []


def shop(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink/products")
    async def get_products(current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Читаем поле business_products из БД
        products_list = await load_products(business_id)
        # row = await db_conn.execute_query("""
        #     SELECT business_products
        #     FROM managers_and_businesses.businesses
        #     WHERE business_id = $1
        # """, (business_id,))
        # if row and row[0].get("business_products") is not None:
        #     raw = row[0]["business_products"]
        #     if isinstance(raw, str):
        #         try:
        #             products_list = json.loads(raw)
        #         except json.JSONDecodeError:
        #             products_list = []
        #     elif isinstance(raw, list):
        #         products_list = raw
        #     else:
        #         products_list = []
        
        # products_list.sort(key=lambda p: p.get("created_at", ""), reverse=True)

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
        existing_products: List[Dict] = await load_products(business_id)
        # row = await db_conn.execute_query("""
        #     SELECT business_products
        #     FROM managers_and_businesses.businesses
        #     WHERE business_id = $1
        # """, (business_id,))
        # if row and row[0].get("business_products") is not None:
        #     raw = row[0]["business_products"]
        #     if isinstance(raw, str):
        #         try:
        #             existing_products = json.loads(raw)
        #         except json.JSONDecodeError:
        #             existing_products = []
        #     elif isinstance(raw, list):
        #         existing_products = raw
        #     else:
        #         existing_products = []

        # 2. Обработка изображения
        allowed_ext = ('jpg','jpeg','png')
        new_images: List[Dict] = []
        if product_images:
            logging.info(f"Получено изображений: {len(product_images)}")

            for upload in product_images:
                fn = upload.filename.lower()
                if not fn.endswith(allowed_ext):
                    raise HTTPException(status_code=400, detail="Неподдерживаемый формат, допустим jpg/jpeg/png")
                try:
                    raw = await upload.read()
                    img = Image.open(io.BytesIO(raw)).convert("RGB")
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=50)
                    filename = f"product_{business_id}_{uuid.uuid4().hex}.jpg"
                    out_path  = os.path.join(UPLOAD_DIR, filename)
                    with open(out_path , "wb") as f:
                        f.write(buf.getvalue())
                    new_images.append({
                        "id": str(uuid.uuid4()),
                        "path": f"/uploads_business/{filename}",
                        "url": f"{url_images}/product/{filename}"
                    })
                except Exception as e:
                    logging.error(f"Ошибка при сохранении изображения товара: {e}")
                    raise HTTPException(status_code=500, detail="Ошибка при обработке изображения товара")

        # Обновление или создание товара
        if product_id:
            product = next((p for p in existing_products if p.get("id") == product_id), None)
            if not product:
                raise HTTPException(status_code=404, detail="Товар не найден")
            
            # 1) Удаляем физически те, кого нет в списке kept_ids
            kept_ids = existing_image_ids or []
            old_images = product.get("images", [])
            for img in old_images:
                if img["id"] not in kept_ids:
                    fp = os.path.join(UPLOAD_DIR, img["path"].split("/")[-1])
                    if os.path.exists(fp):
                        os.remove(fp)
            
            # 2) Воссоздаём kept в порядке kept_ids
            kept: List[Dict] = []
            for img_id in kept_ids:
                found = next((i for i in old_images if i["id"] == img_id), None)
                if found:
                    kept.append(found)

            # 3) Присоединяем новые изображения в конец
            product["images"] = kept + new_images
                
            # Объединяем со свежезагруженными
            product["name"] = product_name
            product["price"] = product_price
            product["quantity"] = product_quantity
            product["description"] = product_description or ""
        else:
            # 1) Сдвигаем все вручную упорядоченные товары на +1,
            #    чтобы освободить «0» для нового
            for p in existing_products:
                if p.get("order") is not None:
                    p["order"] += 1

            # 2) Создаём новый товар с order=0 и вставляем в начало списка
            tz = pytz.timezone('Asia/Almaty')
            created_at = datetime.datetime.now(tz).isoformat()
            new_product = {
                "id": str(uuid.uuid4()),
                "name": product_name,
                "price": product_price,
                "quantity": product_quantity,
                "description": product_description or "",
                "images": new_images,
                "created_at": created_at,
                "order": 0
            }
            existing_products.append(new_product)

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


    @mix_link.post("/mixlink/products/reorder")
    async def reorder_products(
        payload: Dict[str, List[str]] = Body(...),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user["business_id"]

        new_order: List[str] = payload.get("order", [])
        if not isinstance(new_order, list):
            raise HTTPException(status_code=400, detail="Неверный формат порядка")

        # Считываем текущее JSON из БД
        existing_products: List[Dict] = await load_products(business_id)

        # row = await db_conn.execute_query("""
        #     SELECT business_products
        #     FROM managers_and_businesses.businesses
        #     WHERE business_id = $1
        # """, (business_id,))
        # existing_products = []
        # if row and row[0].get("business_products") is not None:
        #     raw = row[0]["business_products"]
        #     existing_products = json.loads(raw) if isinstance(raw, str) else raw

        # Индексируем по ID для быстрого доступа
        prod_map = {p["id"]: p for p in existing_products}

        # Собираем новый массив в переданном порядке
        reordered = []
        for pid in new_order:
            if pid in prod_map:
                reordered.append(prod_map.pop(pid))

        # Оставшиеся (не вошедшие в new_order) — в конец
        reordered.extend(prod_map.values())

        # Выставляем order
        for idx, prod in enumerate(reordered):
            prod["order"] = idx

        # Сохраняем обратно в БД
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_products = $2, updated_at = NOW()
                WHERE business_id = $1
            """, (business_id, json.dumps(reordered)), fetch=False)
        except Exception as e:
            logging.error(f"[reorder_products] Ошибка при обновлении порядка: {e}")
            raise HTTPException(status_code=500, detail="Не удалось сохранить порядок продуктов")

        return {"products": reordered}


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
        existing_products: List[Dict] = await load_products(business_id)

        # existing_products: List[Dict] = []
        # row = await db_conn.execute_query("""
        #     SELECT business_products
        #     FROM managers_and_businesses.businesses
        #     WHERE business_id = $1
        # """, (business_id,))
        # if row and row[0].get("business_products") is not None:
        #     raw = row[0]["business_products"]
        #     if isinstance(raw, str):
        #         try:
        #             existing_products = json.loads(raw)
        #         except json.JSONDecodeError:
        #             existing_products = []
        #     elif isinstance(raw, list):
        #         existing_products = raw
        #     else:
        #         existing_products = []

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

        # Переустановим корректный order у оставшихся:
        for idx, b in enumerate(sorted(existing_products, key=lambda x: (x.get("order") is None, x.get("order") or 0))):
            b["order"] = idx
            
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