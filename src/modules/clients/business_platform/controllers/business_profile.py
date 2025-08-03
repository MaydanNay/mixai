import json
import os
import uuid
import jwt
import logging
from jwt import PyJWTError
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
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        try:
            is_owner = bool(current_user.get("mxr"))

            raw_manager = current_user.get("manager")
            if isinstance(raw_manager, str):
                try:
                    manager = json.loads(raw_manager)
                except json.JSONDecodeError:
                    logging.error(f"Не удалось распарсить manager JSON: {raw_manager}")
                    manager = {}
            else:
                manager = raw_manager or {}

            manager_fullname = manager.get("manager_fullname") or "Менеджер не указал ФИО"
            manager_whatsapp = manager.get("manager_whatsapp") or "Менеджер не указал whatsapp"
            manager_telegram = manager.get("manager_telegram") or "Менеджер не указал telegram"
            manager_phone = manager.get("manager_phone") or "Менеджер не указал номер"
            if_manager = bool(manager)

            return templates.TemplateResponse("business-profile.html", {
                "request": request,
                "username": current_user.get("business_name") or "Укажите название вашего бизнеса",
                "mxr": current_user.get("mxr") or "mxr.kz/",
                "fullname": current_user.get("business_owner_name") or "Укажите ваше ФИО",
                "phone": current_user.get("business_phone") or "Укажите ваш номер телефона",
                "email": current_user.get("business_email") or "Укажите вашу почту",
                "city": current_user.get("business_city") or "Укажите ваш город",
                "cover_image": current_user.get("business_profile_cover_image") or "",
                "avatar_image": current_user.get("business_profile_avatar_image") or "/common/images/default-avatar.svg",
                "is_owner": is_owner,
                "if_manager": if_manager,
                "manager_fullname": manager_fullname,
                "manager_whatsapp": manager_whatsapp,
                "manager_telegram": manager_telegram,
                "manager_phone": manager_phone
            })
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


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
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)

        # ID бизнес‑аккаунта из токена
        business_id = current_user.get("business_id")
        if not business_id:
            raise HTTPException(status_code=400, detail="Нет данных бизнес‑аккаунта")

        # Отзовём текущий refresh_token, если есть
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass

        # Удалим бизнес, и «отключим» у пользователя пометку is_business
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


    @business_router.post("/profile/switch-user")
    async def switch_to_business(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        # Проверка аутентификации
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)

        # Отзовём старый refresh‑токен
        old_payload = {}
        if current_refresh_token:
            try:
                old_payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                old_jti = old_payload.get("jti")
                if old_jti:
                    await revoke_refresh_token(old_jti)
            except PyJWTError:
                old_payload = {}

        # Формируем новый payload.
        role = "user"
        new_jti = str(uuid.uuid4())
        user_id = current_user.get("user_id")
        manager_id = current_user.get("manager_id")
        business_id = current_user.get("business_id")

        try:
            rows = await db_conn.execute_query("""
                SELECT * FROM role.users WHERE user_id = $1;
            """, params=(user_id,),)
        except Exception as e:
            logging.error(f"Ошибка при получении данных для role={role}, phone={phone}: {e}")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        row = rows[0]
        mxr = row.get("mxr")
        phone = row.get("user_phone")

        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": new_jti,
            "active_role": role,
            "accounts": {
                "user": user_id,
                "business": business_id,
                "manager": manager_id,
            }
        }

        # Сгенерируем новые токены
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Сохраним refresh в БД
        await store_refresh_token(token_data)

        # Установим куки и редирект
        response = RedirectResponse(url="/profile", status_code=302)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response