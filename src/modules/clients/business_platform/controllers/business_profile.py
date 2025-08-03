import os
import jwt
import uuid
import json
import logging
from jwt import PyJWTError
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, Response, HTTPException, status

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import (
    revoke_refresh_token,
    create_access_token,
    create_refresh_token,
    store_refresh_token
)

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

def business_profile(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/profile", response_class=HTMLResponse)
    async def get_business_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        is_owner = bool(current_user.get("mxr"))

        accounts = current_user["accounts"]
        personal_accounts = []
        business_accounts = []

        # Личный аккаунт
        if accounts.get("user"):
            rows = await db_conn.execute_query("""
                SELECT r.user_id, r.user_name AS username, r.user_profile_avatar_image AS avatar_url, m.mxr
                FROM role.users r
                JOIN mxr.mixlink m ON r.user_id = m.user_id
                WHERE r.user_id = $1
            """, params=(accounts["user"],))
            for r in rows:
                personal_accounts.append({
                    "user_id": r["user_id"],
                    "username": r["username"],
                    "avatar_url": r["avatar_url"] or "/common/images/default-avatar.svg",
                    "mxr": r["mxr"],
                    "is_current": current_user.get("active_role") == "user"
                })

        # Бизнес-аккаунт
        if accounts.get("business"):
            rows = await db_conn.execute_query("""
                SELECT business_id, business_name AS username, business_profile_avatar_image AS avatar_url, mxr
                FROM role.businesses
                WHERE business_id = $1
            """, params=(accounts["business"],))
            for r in rows:
                business_accounts.append({
                    "business_id": r["business_id"],
                    "username": r["username"],
                    "avatar_url": r["avatar_url"] or "/common/images/default-avatar.svg",
                    "mxr": r["mxr"],
                    "is_current": current_user.get("active_role") == "business"
                })

        raw_manager = current_user.get("manager")
        if isinstance(raw_manager, str):
            try:
                manager = json.loads(raw_manager)
            except json.JSONDecodeError:
                logging.error(f"Не удалось распарсить manager JSON: {raw_manager}")
                manager = {}
        else:
            manager = raw_manager or {}
        manager_fullname = manager.get("manager_fullname") or ""
        manager_whatsapp = manager.get("manager_whatsapp") or ""
        manager_telegram = manager.get("manager_telegram") or ""
        manager_phone = manager.get("manager_phone") or ""
        if_manager = bool(manager)

        return templates.TemplateResponse("business-profile.html", {
            "request": request,
            "username": current_user.get("business_name") or "Укажите название бизнеса",
            "mxr": current_user.get("mxr") or "mxr.kz/",
            "fullname": current_user.get("business_owner_name") or "Укажите ФИО",
            "phone": current_user.get("business_phone") or "Укажите номер телефона",
            "email": current_user.get("business_email") or "Укажите почту",
            "city": current_user.get("business_city") or "Укажите город",
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or "/common/images/default-avatar.svg",
            
            "is_owner": is_owner,
            "if_manager": if_manager,
            
            "personal_accounts": personal_accounts,
            "business_accounts": business_accounts,

            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone
        })

    @business_router.get("/business/profile-data")
    async def get_business_profile_data(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return {
            "username": current_user.get("business_name") or "",
            "mxr": current_user.get("mxr") or "",
            "fullname": current_user.get("business_owner_name") or "",
            "phone": current_user.get("business_phone") or "",
            "email": current_user.get("business_email") or "",
            "city": current_user.get("business_city") or "",
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or ""
        }
    
    @business_router.get("/business/logout")
    async def logout(current_refresh_token: str = Cookie(None)):
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass
            
        redirect_response = RedirectResponse(url="/business/login", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")
        
        return redirect_response

    @business_router.post("/business/delete")
    async def delete_business_account(
        request: Request, current_user: dict = Depends(get_current_entity), current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)

        # Провека ID бизнес‑аккаунта
        business_id = current_user.get("business_id")
        if not business_id:
            raise HTTPException(status_code=400, detail="Нет данных бизнес‑аккаунта")

        # Отзовём текущий refresh_token
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass

        try:
            # Удаляем бизнес-аккаунт
            await db_conn.execute_query("""
                DELETE FROM role.businesses WHERE business_id = $1;
            """, params=(business_id,), fetch=False)

            # Удаляем аккаунт mixlink
            await db_conn.execute_query("""
                DELETE FROM mxr.mixlink WHERE user_id = $1;
            """, params=(business_id,), fetch=False)

            # Сбрасываем флаг у пользователя
            await db_conn.execute_query("""
                UPDATE role.users
                SET is_business = FALSE, business_id = NULL
                WHERE business_id = $1;
            """, params=(business_id,), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при удалении бизнес‑аккаунта {business_id}: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить бизнес‑аккаунт")

        # Очищаем куки и редиректим на главную
        response = RedirectResponse(url="/", status_code=302)
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

        return response