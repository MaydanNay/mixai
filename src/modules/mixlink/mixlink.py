import io
import os
import json
import uuid
import logging
import validators
from PIL import Image
from urllib.parse import urlparse
from typing import Dict, List, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.bots.utils.process_user_image import resize_image, compress_image
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business_profile"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_platform_icon(url):
    platforms = {
        'youtube': '/mixlink/widgets/images/youtube.png',
        'pinterest': '/mixlink/widgets/images/pinterest.png',
        'x': '/mixlink/widgets/images/x.png',
        'instagram': '/mixlink/widgets/images/instagram.png',
        'whatsapp': '/mixlink/widgets/images/whatsapp.png',
        'telegram': '/mixlink/widgets/images/telegram.png',
        'artstation': '/mixlink/widgets/images/artstation.png',
        'behance': '/mixlink/widgets/images/behance.png',
        'facebook': '/mixlink/widgets/images/facebook.png',
        'spotify': '/mixlink/widgets/images/spotify.png',
        'tiktok': '/mixlink/widgets/images/tiktok.png',
    }
    for key in platforms:
        if key in url.lower():
            return platforms[key]
    return '/mixlink/widgets/images/link.png'


def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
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


    @mix_link.post("/mixlink/products/save")
    async def save_products(
        request: Request,
        product_image: UploadFile = File(None),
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

        # 2. Обработать изображение, если оно пришло
        image_path = None
        if product_image and product_image.filename:
            try:
                raw = await product_image.read()
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                
                # При желании можно ресайзить (пример функции resize_image)
                # img = resize_image(img, some_size)

                # Преобразуем в WEBP с качеством 50%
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

        if not product_id and image_path is None:
            raise HTTPException(status_code=400, detail="Изображение товара обязательно для нового товара")

        # 3. Если передан product_id — обновляем существующий товар, иначе — создаём новый
        if product_id:
            product = next((p for p in existing_products if p.get("id") == product_id), None)
            if not product:
                raise HTTPException(status_code=404, detail="Товар не найден")

            # Обновляем поля (если пришло image_path, перезаписываем, иначе сохраняем старое)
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

        # 4. Сохраняем обновлённый массив back в БД
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_products = $2, updated_at = NOW()
                WHERE business_id = $1
            """, (business_id, json.dumps(existing_products)), fetch=False)
        except Exception as e:
            logging.error(f"[save_products] Ошибка при обновлении business_products: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при сохранении товара в базе")

        # 5. Возвращаем весь актуальный список товаров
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


    # @mix_link.post("/mixlink/save_block")
    # async def save_block(
    #     request: Request,
    #     block_image: UploadFile = File(None),
    #     block_url: str = Form(None),
    #     block_size: str = Form(...),
    #     bg_position: str = Form(None),
    #     block_id: Optional[str] = Form(None),
    #     existing_image: Optional[str] = Form(None),
    #     current_user: dict = Depends(get_current_user_optional)
    # ):
    #     if current_user is None:
    #         raise HTTPException(status_code=401, detail="Неавторизованный")
    #     business_id = current_user.get("business_id")

    #     # Считываем текущие блоки из БД
    #     existing_blocks = []
    #     row = await db_conn.execute_query("""
    #         SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
    #     """, (business_id,))
    #     if row and row[0].get("business_blocks") is not None:
    #         raw = row[0]["business_blocks"]
    #         if isinstance(raw, str):
    #             try:
    #                 existing_blocks = json.loads(raw)
    #             except json.JSONDecodeError:
    #                 existing_blocks = []
    #         elif isinstance(raw, list):
    #             existing_blocks = raw
    #         else:
    #             existing_blocks = []
    #     else:
    #         existing_blocks = []

    #     # Валидация URL (если заполнено)
    #     if block_url and not validators.url(block_url):
    #         raise HTTPException(status_code=400, detail="Некорректный URL")
    #     if block_url:
    #         parsed = urlparse(block_url)
    #         if parsed.scheme not in ("http", "https"):
    #             raise HTTPException(status_code=400, detail="URL должен начинаться с http:// или https://")

    #     # Если прислали файл – сохраняем его и формируем новый путь
    #     block_path = None
    #     if block_image and block_image.filename:
    #         try:
    #             # Читаем «сырые» байты и открываем PIL-объект
    #             raw = await block_image.read()
    #             img = Image.open(io.BytesIO(raw)).convert("RGB")

    #             # Жестко ресайзим до нужного размера блока
    #             img = resize_image(img, block_size)

    #             # Сжимаем в JPEG (quality можно регулировать)
    #             jpeg_io = compress_image(img, quality=30, format="WEBP")
    #             if jpeg_io is None:
    #                 raise Exception("compress_image_to_bytes вернул None")

    #             # Сохраняем на диск под новым именем
    #             filename = f"block_{business_id}_{uuid.uuid4().hex}.webp"
    #             fullpath = os.path.join(UPLOAD_DIR, filename)
    #             with open(fullpath, "wb") as f:
    #                 f.write(jpeg_io.getvalue())

    #             # Отмечаем публичный путь
    #             block_path = f"/uploads_business/{filename}"
    #         except Exception as e:
    #             logging.error(f"Ошибка при сохранении изображения блока: {e}")
    #             raise HTTPException(status_code=500, detail="Ошибка при обработке изображения")

    #     # Если block_id пришёл – обновляем существующий блок
    #     if block_id:
    #         block = next((b for b in existing_blocks if b.get("id") == block_id), None)
    #         if not block:
    #             raise HTTPException(status_code=404, detail="Блок не найден")

    #         # Если есть новый путь картинки – перезапишем, иначе оставим существующую
    #         if block_path:
    #             block["image"] = block_path
    #         else:
    #             block["image"] = block.get("image", existing_image)

    #         # Всегда записываем новые size и bg_position и url, даже если файла нет
    #         block["size"] = block_size
    #         block["url"] = block_url or block.get("url", "")
    #         block["bg_position"] = bg_position or block.get("bg_position", "center center")
    #     else:
    #         if not block_path:
    #             raise HTTPException(status_code=400, detail="Файл изображения обязателен для нового блока")
    #         new_block = {
    #             "id": str(uuid.uuid4()),
    #             "image": block_path,
    #             "url": block_url or "",
    #             "size": block_size,
    #             "bg_position": bg_position or "center center"
    #         }
    #         existing_blocks.append(new_block)

    #     # Сохраняем обновлённый список блоков в БД
    #     await db_conn.execute_query("""
    #         UPDATE managers_and_businesses.businesses
    #         SET business_blocks = $2
    #         WHERE business_id = $1
    #     """, (business_id, json.dumps(existing_blocks)), fetch=False)

    #     return {"url": "/business/mixlink"}


    # @mix_link.post("/mixlink/delete_block")
    # async def delete_block(
    #     payload: Dict[str, str],
    #     current_user: dict = Depends(get_current_user_optional)
    # ):
    #     if current_user is None:
    #         raise HTTPException(status_code=401, detail="Неавторизованный")
    #     business_id = current_user.get("business_id")

    #     # Сначала извлекаем block_id из payload
    #     block_id = payload.get("id")
    #     if not block_id:
    #         raise HTTPException(status_code=400, detail="ID блока обязателен")

    #     # Затем получаем текущее значение business_blocks из БД
    #     row = await db_conn.execute_query("""
    #             SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
    #         """, (business_id,))
    #     if row and row[0].get("business_blocks") is not None:
    #         raw = row[0]["business_blocks"]
    #         if isinstance(raw, str):
    #             try:
    #                 existing_blocks: List[Dict] = json.loads(raw)
    #             except json.JSONDecodeError:
    #                 logging.error(f"[delete_block] Невалидный JSON в business_blocks: {raw}")
    #                 existing_blocks = []
    #         elif isinstance(raw, list):
    #             existing_blocks = raw
    #         else:
    #             logging.error(f"[delete_block] Unexpected type for business_blocks: {type(raw)}")
    #             existing_blocks = []
    #     else:
    #         existing_blocks = []

    #     # Логируем уже после того, как block_id и existing_blocks определены
    #     logging.info(f"[delete_block] Получен ID = {block_id}, имеющиеся блоки: {existing_blocks}")

    #     # Находим и удаляем блок
    #     block_to_delete = next((block for block in existing_blocks if block.get("id") == block_id), None)
    #     if not block_to_delete:
    #         raise HTTPException(status_code=404, detail="Блок не найден")
    #     existing_blocks.remove(block_to_delete)

    #     # Сохраняем обратно в БД
    #     try:
    #         await db_conn.execute_query("""
    #             UPDATE managers_and_businesses.businesses
    #             SET business_blocks = $2
    #             WHERE business_id = $1
    #         """, (business_id, json.dumps(existing_blocks)), fetch=False)
    #     except Exception as e:
    #         logging.error(f"[delete_block] Ошибка при обновлении business_blocks: {e}")
    #         raise HTTPException(status_code=500, detail="Ошибка при обновлении блоков в базе")

    #     return {"status": "ok"}




    @mix_link.post("/mixlink/save_block")
    async def save_block(
        request: Request,
        block_type: str = Form(...),
        block_image: UploadFile = File(None),
        block_url: Optional[str] = Form(None),
        block_size: Optional[str] = Form(None),
        bg_position: Optional[str] = Form(None),
        block_id: Optional[str] = Form(None),
        existing_image: Optional[str] = Form(None),
        title: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        align: Optional[str] = Form(None),
        size: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        existing_blocks = []
        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks = json.loads(raw)
                except json.JSONDecodeError:
                    existing_blocks = []
            elif isinstance(raw, list):
                existing_blocks = raw
            else:
                existing_blocks = []
        else:
            existing_blocks = []

        if block_type == "text":
            if block_id:
                block = next((b for b in existing_blocks if b.get("id") == block_id), None)
                if not block:
                    raise HTTPException(status_code=404, detail="Блок не найден")
                block["title"] = title
                block["description"] = description
                block["align"] = align
                block["size"] = size
            else:
                new_block = {
                    "id": str(uuid.uuid4()),
                    "type": "text",
                    "title": title,
                    "description": description,
                    "align": align,
                    "size": size
                }
                existing_blocks.append(new_block)
        elif block_type == "image":
            if block_url and not validators.url(block_url):
                raise HTTPException(status_code=400, detail="Некорректный URL")
            if block_url:
                parsed = urlparse(block_url)
                if parsed.scheme not in ("http", "https"):
                    raise HTTPException(status_code=400, detail="URL должен начинаться с http:// или https://")

            block_path = None
            if block_image and block_image.filename:
                try:
                    raw = await block_image.read()
                    img = Image.open(io.BytesIO(raw)).convert("RGB")
                    img = resize_image(img, block_size)
                    jpeg_io = compress_image(img, quality=30, format="WEBP")
                    if jpeg_io is None:
                        raise Exception("compress_image_to_bytes вернул None")
                    filename = f"block_{business_id}_{uuid.uuid4().hex}.webp"
                    fullpath = os.path.join(UPLOAD_DIR, filename)
                    with open(fullpath, "wb") as f:
                        f.write(jpeg_io.getvalue())
                    block_path = f"/uploads_business/{filename}"
                except Exception as e:
                    logging.error(f"Ошибка при сохранении изображения блока: {e}")
                    raise HTTPException(status_code=500, detail="Ошибка при обработке изображения")

            if block_id:
                block = next((b for b in existing_blocks if b.get("id") == block_id), None)
                if not block:
                    raise HTTPException(status_code=404, detail="Блок не найден")
                if block_path:
                    block["image"] = block_path
                else:
                    block["image"] = block.get("image", existing_image)
                block["size"] = block_size
                block["url"] = block_url or block.get("url", "")
                block["bg_position"] = bg_position or block.get("bg_position", "center center")
            else:
                if not block_path:
                    raise HTTPException(status_code=400, detail="Файл изображения обязателен для нового блока")
                new_block = {
                    "id": str(uuid.uuid4()),
                    "type": "image",
                    "image": block_path,
                    "url": block_url or "",
                    "size": block_size,
                    "bg_position": bg_position or "center center"
                }
                existing_blocks.append(new_block)

        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_blocks = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(existing_blocks)), fetch=False)

        return {"url": "/business/mixlink"}

    @mix_link.post("/mixlink/delete_block")
    async def delete_block(
        payload: Dict[str, str],
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        block_id = payload.get("id")
        if not block_id:
            raise HTTPException(status_code=400, detail="ID блока обязателен")

        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks: List[Dict] = json.loads(raw)
                except json.JSONDecodeError:
                    existing_blocks = []
            elif isinstance(raw, list):
                existing_blocks = raw
            else:
                existing_blocks = []
        else:
            existing_blocks = []

        block_to_delete = next((block for block in existing_blocks if block.get("id") == block_id), None)
        if not block_to_delete:
            raise HTTPException(status_code=404, detail="Блок не найден")
        existing_blocks.remove(block_to_delete)

        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_blocks = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(existing_blocks)), fetch=False)

        return {"status": "ok"}























    @mix_link.get("/business/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Проверяем, является ли пользователь бизнесом
        role = current_user.get("role")
        if role != "business":
            logging.info("Доступ в личный кабинет бизнеса доступен только business")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Извлекаем из базы текущее значение business_links (JSONB)
        existing_links = []
        row = await db_conn.execute_query("""
            SELECT business_links FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (current_user["business_id"],))
        if row and row[0].get("business_links") is not None:
            business_links_data = row[0]["business_links"]
            if isinstance(business_links_data, str):
                try:
                    existing_links = json.loads(business_links_data)
                except json.JSONDecodeError:
                    logging.error("Ошибка при парсинге business_links: данные не являются корректным JSON")
                    existing_links = []
            elif isinstance(business_links_data, list):
                existing_links = business_links_data
            else:
                logging.error(f"Неподдерживаемый тип данных для business_links: {type(business_links_data)}")
                existing_links = []
            
        # Обрабатываем ссылки, добавляя иконки только для корректных словарей
        for link in existing_links:
            if isinstance(link, dict) and 'url' in link:
                link['icon'] = get_platform_icon(link['url'])
                
        # Вычитываем поле business_blocks из БД:
        blocks = []
        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (current_user["business_id"],))
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    blocks = json.loads(raw)
                except json.JSONDecodeError:
                    blocks = []
            elif isinstance(raw, list):
                blocks = raw
            else:
                blocks = []
        try:
            return templates.TemplateResponse("basic/html/main.html", {
                "request": request,
                "current_user": current_user,
                "mxr": current_user.get("mxr") or "mxr.kz/",
                "description": current_user.get("business_description") or "",
                "cover_image": current_user.get("business_profile_cover_image") or None,
                "avatar_image": current_user.get("business_profile_avatar_image") or None,
                "links": existing_links,
                "blocks": blocks
            })
        except Exception as e:
            logging.error(f"Ошибка получения данных из куки: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка получения данных из куки: {str(e)}")




























    @mix_link.get("/mxr", response_class=HTMLResponse)
    async def _get_mxr(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        mxr = current_user.get("mxr")
        if not mxr:
            logging.info(f"mxr отсутствует")
            return RedirectResponse(url=f"/business/login", status_code=303)
            
        return RedirectResponse(url=f"/{mxr}", status_code=303)

    @mix_link.get("/{mxr}", response_class=HTMLResponse)
    async def get_public_mxr(request: Request, mxr: str, current_user: dict = Depends(get_current_user_optional)):
        # Находим в БД запись, у которой mxr = переданное в URL
        row = await db_conn.execute_query("""
            SELECT business_id, business_description, business_profile_cover_image,
                business_profile_avatar_image, business_links, business_blocks, business_products
            FROM managers_and_businesses.businesses
            WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Страница не найдена")

        # Распарсим ссылки и блоки из JSON-строк
        biz = row[0]
        existing_links = []
        if biz.get("business_links"):
            try:
                existing_links = json.loads(biz["business_links"])
            except:
                existing_links = []

        # Добавим иконки к ссылкам, если нужно
        for link in existing_links:
            if isinstance(link, dict) and link.get("url"):
                link["icon"] = get_platform_icon(link["url"])

        blocks = []
        if biz.get("business_blocks"):
            try:
                blocks = json.loads(biz["business_blocks"])
            except:
                blocks = []

        # 3. Распарсим бизнес-продукты из JSON-строки
        products = []
        if biz.get("business_products"):
            try:
                products = json.loads(biz["business_products"])
            except:
                products = []

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            owner_mxr = current_user.get("mxr")
            if owner_mxr and owner_mxr == mxr:
                is_owner = True

        logging.info(f"[products] {products}")
        
        return templates.TemplateResponse("basic/html/public-owner.html", {
            "request": request,
            "mxr": mxr,
            "description": biz.get("business_description") or "",
            "cover_image": biz.get("business_profile_cover_image") or None,
            "avatar_image": biz.get("business_profile_avatar_image") or None,
            "links": existing_links,
            "blocks": blocks,
            "products": products,
            "is_owner": is_owner
        })
    
    @mix_link.post("/mixlink/save")
    async def save_mixlink(
        mxr: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        links: Optional[str] = Form(None),
        cover_image: UploadFile = File(None),
        avatar_image: UploadFile = File(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        business_id = current_user.get("business_id")

        if description and len(description) > 300:
            raise HTTPException(status_code=400, detail="Описание не должно превышать 300 символов")
        
        # Достанем старые значения из current_user
        old_mxr = current_user.get("mxr") or None
        old_description = current_user.get("business_description") or None
        old_cover = current_user.get("business_profile_cover_image") or None
        old_avatar = current_user.get("business_profile_avatar_image") or None

        # Обновляем mxr
        if mxr is not None and mxr.strip():
            new_mxr = mxr.strip()
        else:
            new_mxr = old_mxr

        # Обновляем description
        if description is not None:
            new_description = description.strip()
        else:
            new_description = old_description

        # Обрабатываем новую обложку (cover_image), если он есть
        current_cover = old_cover
        if cover_image and cover_image.filename:
            try:
                # Удаляем старую обложку, если была
                if old_cover:
                    try:
                        os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_cover)))
                    except Exception:
                        pass

                cover_bytes = await cover_image.read()
                image = Image.open(io.BytesIO(cover_bytes))
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Ресайз
                if image.width > 3840 or image.height > 2160:
                    image = image.resize((image.width // 4, image.height // 4), Image.Resampling.LANCZOS)
                elif image.width > 2560 or image.height > 1440:
                    image = image.resize((image.width // 3, image.height // 3), Image.Resampling.LANCZOS)
                elif image.width > 1280 or image.height > 720:
                    image = image.resize((image.width // 2, image.height // 2), Image.Resampling.LANCZOS)

                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                cover_filename = f"cover_{business_id}_{os.path.splitext(cover_image.filename)[0]}.webp"
                cover_full = os.path.join(UPLOAD_DIR, cover_filename)
                with open(cover_full, "wb") as f:
                    f.write(output_buffer.read())

                current_cover = f"/uploads_business/{cover_filename}"
                await cover_image.close()
            except Exception as e:
                logging.error(f"Ошибка при сохранении обложки: {e}")
                raise HTTPException(status_code=500, detail=f"Неверный формат файла обложки: {e}")
        else:
            current_cover = old_cover

        # Обрабатываем новый аватар (avatar_image), если он есть
        current_avatar = old_avatar
        if avatar_image and avatar_image.filename:
            try:
                avatar_bytes = await avatar_image.read()
                image = Image.open(io.BytesIO(avatar_bytes))
                if image.mode != "RGB":
                    image = image.convert("RGB")

                # Ресайз
                if image.width > 1080 or image.height > 1080:
                    image = image.resize((image.width // 4, image.height // 4), Image.Resampling.LANCZOS)
                elif image.width > 512 or image.height > 512:
                    image = image.resize((image.width // 2, image.height // 2), Image.Resampling.LANCZOS)

                output_buffer = io.BytesIO()
                image.save(output_buffer, format="WEBP", quality=85, method=6)
                output_buffer.seek(0)

                avatar_filename = f"avatar_{business_id}_{os.path.splitext(avatar_image.filename)[0]}.webp"
                avatar_full = os.path.join(UPLOAD_DIR, avatar_filename)
                with open(avatar_full, "wb") as f:
                    f.write(output_buffer.read())

                current_avatar = f"/uploads_business/{avatar_filename}"
                await avatar_image.close()
            except Exception as e:
                logging.error(f"Ошибка при сохранении аватара: {e}")
                raise HTTPException(status_code=500, detail=f"Неверный формат файла аватара: {e}")
        else:
            current_avatar = old_avatar

        # Разбираем JSON‐строку links в список Python-объектов
        link_list: List[Dict[str, str]] = []
        if links:
            try:
                parsed = json.loads(links)
                if not isinstance(parsed, list):
                    raise ValueError("Ожидался список ссылок")
                for item in parsed:
                    if not isinstance(item, dict) or "url" not in item or "title" not in item:
                        raise ValueError("Неправильный формат элемента ссылки")
                link_list = parsed
            except (ValueError, json.JSONDecodeError):
                raise HTTPException(status_code=400, detail="Поле links должно быть JSON‐массивом объектов {title,url}")
        
        # Обновляем запись в БД
        query = """
            UPDATE managers_and_businesses.businesses
            SET mxr = $2,
                business_description = $3,
                business_profile_cover_image = $4,
                business_profile_avatar_image = $5,
                business_links = $6,
                updated_at = NOW()
            WHERE business_id = $1
        """
        params = (business_id, new_mxr, new_description, current_cover, current_avatar, json.dumps(link_list))
        try:
            await db_conn.execute_query(query, params, fetch=False)
            return {"url": f"/{new_mxr}"}
        except Exception as e:
            logging.error(f"Ошибка базы данных: {e}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {e}")

    @mix_link.post("/mixlink/delete/avatar")
    async def delete_avatar(current_user: dict = Depends(get_current_user_optional)):
        if not current_user:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Получаем старый путь аватара, чтобы удалить файл
        row = await db_conn.execute_query("""
                SELECT business_profile_avatar_image FROM managers_and_businesses.businesses WHERE business_id = $1
            """, (business_id,))
        old_avatar = row[0].get("business_profile_avatar_image") if row else None
        if old_avatar:
            try:
                os.remove(os.path.join(UPLOAD_DIR, os.path.basename(old_avatar)))
            except Exception:
                pass
        try:
            await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET business_profile_avatar_image = NULL
                WHERE business_id = $1
            """, (business_id,), fetch=False)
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
        row = await db_conn.execute_query("""
                SELECT business_profile_cover_image FROM managers_and_businesses.businesses WHERE business_id = $1
            """, (business_id,))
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
