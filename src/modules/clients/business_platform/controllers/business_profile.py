import os
import jwt
import uuid
import json
import logging
from jwt import PyJWTError
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, HTTPException, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.clients.user_platform.controllers.user_profile import _switch_role
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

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
        main_user_id = current_user["accounts"]["main_user"]
        personal_accounts = current_user.get("personal_accounts", [])
        business_accounts = current_user.get("business_accounts", [])

        # Парсим manager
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

        logging.info(f"▶️ personal_accounts = {personal_accounts}")
        logging.info(f"▶️ business_accounts = {business_accounts}")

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
            
            "main_user_id": main_user_id,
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
    async def business_logout(
        response: Response,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        if current_user is None or current_user["active_role"] != "business":
            return RedirectResponse(url="/business/login", status_code=302)
        
        # Отзываем текущий refresh-токен
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass
        
        # Удаляем связь этого бизнес-аккаунта из auth.user_accounts
        main_user = current_user["accounts"]["main_user"]
        business_id = current_user.get("business_id")
        if business_id:
            try:
                await db_conn.execute_query("""
                    DELETE FROM auth.user_accounts
                    WHERE main_user_id = $1 AND account_type = 'business' AND account_id = $2
                """, params=(main_user, business_id),)
            except Exception as e:
                logging.error(f"Ошибка удаления связи business_account {business_id}: {e}")

        # Смотрим, какие аккаунты остались у main_user
        remaining = await db_conn.execute_query("""
            SELECT account_type, account_id
            FROM auth.user_accounts
            WHERE main_user_id = $1
            ORDER BY
                CASE WHEN account_type = 'user' THEN 0 ELSE 1 END, account_id
        """, params=(main_user,),)
        
        # Если остались — автоматически переключаем на первый
        if remaining:
            next_role, next_id = remaining[0]["account_type"], remaining[0]["account_id"]
            return await _switch_role(
                current_user,
                current_refresh_token,
                next_role,
                next_id,
            )
        
        redirect_response = RedirectResponse(url="/business/login", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")
        redirect_response.delete_cookie("role")
        
        return redirect_response

    @business_router.post("/business/delete")
    async def delete_business_account(
        request: Request, 
        current_user: dict = Depends(get_current_entity), 
        current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)

        # Провека бизнес‑аккаунта
        main_user = current_user["accounts"]["main_user"]
        business_id = current_user.get("business_id")
        if not business_id:
            raise HTTPException(status_code=400, detail="Нет данных бизнес‑аккаунта")

        # Отзываем текущий refresh-токен
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass

        # Посмотрим, что останется после удаления
        remaining = await db_conn.execute_query("""
            SELECT account_type, account_id
            FROM auth.user_accounts
            WHERE main_user_id = $1
            AND NOT (account_type = 'business' AND account_id = $2)
            ORDER BY
                CASE WHEN account_type = 'user' THEN 0 ELSE 1 END, account_id
        """, params=(main_user, business_id),)

        try:
            async with (await db_conn.init_db_pool()).acquire() as conn:
                async with conn.transaction():
                    # Удаляем аккаунт mixlink
                    await db_conn.execute_query("""
                        DELETE FROM mxr.mixlink WHERE user_id = $1;
                    """, params=(business_id,), fetch=False)

                    # Удаляем связь в user_accounts
                    await conn.execute("""
                        DELETE FROM auth.user_accounts
                        WHERE main_user_id = $1 AND account_type = 'business' AND account_id = $2
                    """, main_user, business_id,)

                    # Отзываем все refresh_tokens этого бизнеса
                    await conn.execute("""
                        UPDATE auth.refresh_tokens
                        SET revoked = TRUE
                        WHERE user_id = $1
                    """, business_id,)

                    # Удаляем бизнес-аккаунт
                    await db_conn.execute("""
                        DELETE FROM role.businesses WHERE business_id = $1;
                    """, business_id,)

                    # Сбрасываем флаг у пользователя
                    await db_conn.execute("""
                        UPDATE role.users
                        SET is_business = FALSE, business_id = NULL
                        WHERE business_id = $1;
                    """, business_id,)
        except Exception as e:
            logging.error(f"Ошибка при удалении бизнес‑аккаунта {business_id}: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить бизнес‑аккаунт")

        # Если остались аккаунты — переключаемся
        if remaining:
            next_role, next_id = remaining[0]["account_type"], remaining[0]["account_id"]
            return await _switch_role(
                current_user,
                current_refresh_token,
                next_role,
                next_id,
            )
        
        # Очищаем куки и редиректим на главную
        response = RedirectResponse(url="/business/login", status_code=302)
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")
        response.delete_cookie("role")

        return response