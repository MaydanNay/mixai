import io
import os
import json
import uuid
import pytz
import logging
from PIL import Image
from datetime import datetime
from typing import Dict, List, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from qdrant_client.models import Filter, FieldCondition, MatchValue, FilterSelector
from fastapi import APIRouter, Body, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
# from src.modules.qdrant.ingest import insert_qdrant, qdrant
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

url_images = os.getenv("URL_IMAGES")
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

async def load_products(mxr: str) -> List[Dict]:
    row = await db_conn.execute_query("""
        SELECT products FROM mxr.mixlink 
        WHERE mxr = $1
    """, (mxr,))
    raw = (row[0] if row else {}).get("products")
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logging.warning(f"Invalid JSON for products of {mxr}")
            return []
    if isinstance(raw, list):
        return raw
    
    return []


def shop(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink/products")
    async def get_products(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user.get("mxr")

        # Читаем products из БД
        products_list = await load_products(mxr)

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
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user.get("mxr")
        agent_id = current_user.get("agent_id")

        # Считываем текущее значение business_products из БД
        existing_products: List[Dict] = await load_products(mxr)

        # Обработка изображения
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
                    filename = f"product_{mxr}_{uuid.uuid4().hex}.jpg"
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
            
            # Удаляем физически те, кого нет в списке kept_ids
            kept_ids = existing_image_ids or []
            old_images = product.get("images", [])
            for img in old_images:
                if img["id"] not in kept_ids:
                    fp = os.path.join(UPLOAD_DIR, img["path"].split("/")[-1])
                    if os.path.exists(fp):
                        os.remove(fp)
            
            # Воссоздаём kept в порядке kept_ids
            kept: List[Dict] = []
            for img_id in kept_ids:
                found = next((i for i in old_images if i["id"] == img_id), None)
                if found:
                    kept.append(found)

            # Присоединяем новые изображения в конец
            product["images"] = kept + new_images
                
            # Объединяем со свежезагруженными
            product["name"] = product_name
            product["price"] = product_price
            product["quantity"] = product_quantity
            product["description"] = product_description
        else:
            # Сдвигаем все вручную упорядоченные товары на +1, чтобы освободить «0» для нового
            for p in existing_products:
                if p.get("order") is not None:
                    p["order"] += 1

            # Создаём новый товар с order=0 и вставляем в начало списка
            tz = pytz.timezone('Asia/Almaty')
            created_at = datetime.now(tz).isoformat()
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

        try:
            # Сохранение в БД
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET products = $2, 
                        updated_at = NOW()
                WHERE mxr = $1
            """, (mxr, json.dumps(existing_products)), fetch=False)
        except Exception as e:
            logging.error(f"[save_products] Ошибка при обновлении products: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при сохранении товара в базе")

        # Сохраняем в векторную БД
        # records_for_ingest = [
        #     {"id": p["id"], "text": f"{p['name']} {p.get('description', '')}"} 
        #     for p in existing_products]
        # await insert_qdrant(agent_id, records_for_ingest, "mixlink_shop")

        return {"products": existing_products}


    @mix_link.post("/mixlink/products/reorder")
    async def reorder_products(
        request: Request, 
        payload: Dict[str, List[str]] = Body(...), 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user["mxr"]

        new_order: List[str] = payload.get("order", [])
        if not isinstance(new_order, list):
            raise HTTPException(status_code=400, detail="Неверный формат порядка")

        # Считываем текущее JSON из БД
        existing_products: List[Dict] = await load_products(mxr)

        # Индексируем по ID для быстрого доступа
        prod_map = {p["id"]: p for p in existing_products}

        # Собираем новый массив в переданном порядке
        reordered = []
        for pid in new_order:
            if pid in prod_map:
                reordered.append(prod_map.pop(pid))

        # Оставшиеся (не вошедшие в new_order) - в конец
        reordered.extend(prod_map.values())

        # Выставляем order
        for idx, prod in enumerate(reordered):
            prod["order"] = idx

        # Сохраняем обратно в БД
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET products = $2, 
                        updated_at = NOW()
                WHERE mxr = $1
            """, (mxr, json.dumps(reordered)), fetch=False)
        except Exception as e:
            logging.error(f"[reorder_products] Ошибка при обновлении порядка: {e}")
            raise HTTPException(status_code=500, detail="Не удалось сохранить порядок продуктов")

        return {"products": reordered}


    @mix_link.delete("/mixlink/products/delete")
    async def delete_product(
        request: Request, payload: Dict[str, str], current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        mxr = current_user.get("mxr")

        product_id = payload.get("product_id")
        if not product_id:
            raise HTTPException(status_code=400, detail="product_id обязателен")

        # Считываем текущий JSON из БД
        existing_products: List[Dict] = await load_products(mxr)

        # Найти и удалить товар по id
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
            
        # Обновляем БД, записываем новый JSON
        try:
            await db_conn.execute_query("""
                UPDATE mxr.mixlink
                    SET products = $2, 
                        updated_at = NOW()
                WHERE mxr = $1
            """, (mxr, json.dumps(existing_products)), fetch=False)
        except Exception as e:
            logging.error(f"[delete_product] Ошибка при обновлении products: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при удалении товара")

        # # Удаляем все векторные фрагменты в Qdrant по фильтру doc_id
        # try:
        #     await qdrant.delete(
        #         collection_name="mixlink_shop",
        #         points_selector=FilterSelector(
        #             filter=Filter(must=[
        #                 FieldCondition(key="doc_id", match=MatchValue(value=product_id))
        #             ])
        #         ), wait=True
        #     )
        #     logging.info(f"Deleted vectors for doc_id={product_id} from Qdrant")
        # except Exception as e:
        #     logging.error(f"[delete_product] Ошибка при удалении из Qdrant: {e}")
        #     raise HTTPException(status_code=500, detail="Не удалось удалить из векторной БД")

        return {"products": existing_products}