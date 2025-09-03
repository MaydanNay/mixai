import logging
import os
import json
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Body, File, Form, Request, HTTPException, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_ITEMS = 50
MAX_QTY = 100

def get_platform_icon(url):
    platforms = {
        'youtube': '/mixlink/widgets/images/youtube.png',
        'pinterest': '/mixlink/widgets/images/pinterest.png',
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

def mxr_public(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mxr", response_class=HTMLResponse)
    async def _get_mxr(request: Request, current_user: dict = Depends(get_optional_entity)):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=303)
        
        mxr = current_user.get("mxr")
        if not mxr:
            return RedirectResponse(url="/", status_code=303)
            
        return RedirectResponse(url=f"/{mxr}", status_code=303)

    @mix_link.get("/{mxr}", response_class=HTMLResponse)
    async def get_public_mxr(request: Request, mxr: str, current_user: dict = Depends(get_optional_entity)):
        # Находим в БД данные, у которой mxr = переданное в URL
        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Страница не найдена")
        data_mixlink = row[0]
        
        is_owner = bool(current_user and current_user.get("mxr") == mxr)

        # Распарсим ссылки и блоки из JSON-строк
        existing_links = []
        if data_mixlink.get("links"):
            try:
                existing_links = json.loads(data_mixlink["links"])
            except:
                existing_links = []

        # Добавим иконки к ссылкам
        for link in existing_links:
            if isinstance(link, dict) and link.get("url"):
                link["icon"] = get_platform_icon(link["url"])

        # Распарсим список продуктов
        products = []
        if data_mixlink.get("products"):
            try:
                products = json.loads(data_mixlink["products"])
                products.sort(key=lambda p: p.get("created_at", ""), reverse=True)
            except:
                products = []

        all_blocks = []
        if data_mixlink.get("blocks"):
            try:
                all_blocks = json.loads(data_mixlink["blocks"])
                all_blocks = sorted(all_blocks, key=lambda b: b.get("order", 0))
            except:
                all_blocks = []
                
        business_id = None
        is_manager = False
        is_business = True
        role = data_mixlink.get("role")

        # Определяем, владеет ли этой страницей текущий пользователь
        if role == "user":
            user = await db_conn.execute_query("""
                SELECT * FROM role.users 
                WHERE mxr = $1
            """, (mxr,))
            is_manager = user[0].get("is_manager")
            is_business = user[0].get("is_business")
            mixlink_name = data_mixlink.get("mixlink_name") or user[0].get("user_name")
        elif role == "business":
            user = await db_conn.execute_query("""
                SELECT * FROM role.businesses 
                WHERE mxr = $1
            """, (mxr,))
            mixlink_name = data_mixlink.get("mixlink_name") or user[0].get("business_name")

        return templates.TemplateResponse("basic/html/public-owner.html", {
            "request": request,
            "role": role,
            "mxr": mxr,
            "business_name": mixlink_name,
            "description": data_mixlink.get("mixlink_description") or "",
            "cover_image": data_mixlink.get("profile_cover_image") or None,
            "cover_bg_position": data_mixlink.get("profile_cover_position"),
            "avatar_image": data_mixlink.get("profile_avatar_image") or None,
            "links": existing_links,
            "blocks": all_blocks,
            "products": products,
            "is_owner": is_owner,
            "is_business": is_business,
            "is_manager": is_manager,
        })
    


    @mix_link.post("/{mxr}/order")
    async def create_order(request: Request, mxr: str, payload: dict = Body(...)):
        """Ожидает JSON:
        {
            "cart": [ {name, price, image, quantity}, ... ],
            "customer_name": "...",
            "customer_phone": "...",
            "customer_comment": "..."
        }
        """
        # Валидация минимальная
        cart = payload.get("cart") or []
        if not cart:
            raise HTTPException(status_code=400, detail="Cart is empty")
        if len(cart) > MAX_ITEMS:
            raise HTTPException(status_code=400, detail="Too many items")
        
        customer_name = (payload.get("customer_name") or "").strip()
        customer_phone = (payload.get("customer_phone") or "").strip()
        customer_comment = (payload.get("customer_comment") or "").strip()

        # Проверим что страница существует
        row = await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink 
            WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Page not found")
        data_products_raw = row[0].get("products") if row else None

        # products может быть JSON-строкой
        server_products = {}
        try:
            if data_products_raw:
                prods = json.loads(data_products_raw) if isinstance(data_products_raw, str) else data_products_raw
                # формируем map по id или name
                for p in prods:
                    key = str(p.get("id") or p.get("name") or "")
                    server_products[key] = {
                        "name": p.get("name"),
                        "price": float(p.get("price") or 0)
                    }
        except Exception:
            server_products = {}

        # валидация и пересчёт суммы
        expected_total = 0.0
        sanitized_cart = []
        for item in cart:
            name = str(item.get("name") or "")
            qty = int(item.get("quantity") or 0)
            price_client = float(item.get("price") or 0)
            if qty <= 0 or qty > MAX_QTY:
                raise HTTPException(status_code=400, detail="Invalid quantity")
            # попытка сопоставить по id/name к серверному каталогу
            key = str(item.get("id") or name)
            server_price = None
            if key in server_products:
                server_price = float(server_products[key]["price"])
            # если серверная цена есть — используем её, иначе используем цену клиента но помечаем
            unit_price = server_price if server_price is not None else price_client
            if unit_price < 0:
                raise HTTPException(status_code=400, detail="Invalid price")
            subtotal = unit_price * qty
            expected_total += subtotal
            sanitized_cart.append({"name": name, "price": unit_price, "quantity": qty, "image": item.get("image") or ""})

        # опционально: сравнить с client total (если пришёл)
        client_total = payload.get("total")
        if client_total is not None:
            # сравним с небольшой погрешностью
            if abs(float(client_total) - expected_total) > 0.01:
                # не доверяем клиенту, но можно продолжить или вернуть 400
                raise HTTPException(status_code=400, detail="Total mismatch")

        # ограничение размера payload
        if len(json.dumps(sanitized_cart)) > 50_000:
            raise HTTPException(status_code=400, detail="Payload too large")

        # сохраняем уведомление с серверно-санитизированным cart + totals
        try:
            payload_to_store = {"cart": sanitized_cart, "total": round(expected_total,2)}
            res = await db_conn.execute_query("""
                INSERT INTO mxr.notifications (mxr, type, payload, customer_name, customer_phone, customer_comment)
                VALUES ($1, $2, $3::jsonb, $4, $5, $6) RETURNING id
            """, (mxr, 'order', json.dumps(payload_to_store), customer_name, customer_phone, customer_comment))
            inserted_id = res[0]['id'] if res else None
            return {"ok": True, "id": inserted_id}
        except Exception as e:
            logging.error(f"Error inserting order notification: {e}")
            raise HTTPException(status_code=500, detail="DB error")
