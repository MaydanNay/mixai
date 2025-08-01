import os
import json
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, File, Form, Request, HTTPException, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity

# Папка для сохранения изображений
UPLOAD_DIR = ".uploads/business"
os.makedirs(UPLOAD_DIR, exist_ok=True)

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
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        mxr = current_user.get("mxr")
        if not mxr:
            return RedirectResponse(url="/login", status_code=303)
            
        return RedirectResponse(url=f"/{mxr}", status_code=303)

    @mix_link.get("/{mxr}", response_class=HTMLResponse)
    async def get_public_mxr(request: Request, mxr: str):
        # Находим в БД данные, у которой mxr = переданное в URL
        row = await db_conn.execute_query("""
            SELECT * FROM mxr.mixlink WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Страница не найдена")
        data_mixlink = row[0]
        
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

        is_owner = False
        is_business = True
        role = data_mixlink.get("role")

        # Определяем, владеет ли этой страницей текущий пользователь
        if role == "user":
            user = await db_conn.execute_query("""
                SELECT * FROM role.users WHERE mxr = $1
            """, (mxr,))
            owner_mxr = user[0].get("mxr")
            if owner_mxr and owner_mxr == mxr:
                is_owner = True
            is_business = user[0].get("is_business")
            mixlink_name = data_mixlink.get("mixlink_name") or user.get("user_name")
        
        elif role == "business":
            user = await db_conn.execute_query("""
                SELECT * FROM role.businesses WHERE mxr = $1
            """, (mxr,))
            owner_mxr = user[0].get("mxr")
            if owner_mxr and owner_mxr == mxr:
                is_owner = True
            mixlink_name = data_mixlink.get("mixlink_name") or user.get("business_name")

        elif role == "managers":
            user = await db_conn.execute_query("""
                SELECT * FROM role.managers WHERE mxr = $1
            """, (mxr,))
            owner_mxr = user[0].get("mxr")
            if owner_mxr and owner_mxr == mxr:
                is_owner = True
            mixlink_name = data_mixlink.get("mixlink_name") or user.get("manager_name")
        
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
        })