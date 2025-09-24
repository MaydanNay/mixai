import os
import jwt
import uuid
import json
import logging
from jwt import PyJWTError
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Form, Request, HTTPException, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.clients.user_platform.controllers.switch_role import _switch_role
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

async def delete_business_account_logic(
    request: Request,
    response: Response,
    current_user: dict, 
    refresh_token: str
):
    # Провека бизнес‑аккаунта
    main_user = current_user["accounts"]["main_user"]
    business_id = current_user["accounts"]["business"]

    # Отзываем текущий refresh_token
    try:
        payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
        old_jti = payload.get("jti")
        if old_jti:
            await revoke_refresh_token(old_jti)
            await db_conn.execute_query("""
                DELETE FROM auth.user_accounts 
                WHERE account_id = $1 AND session_jti = $2
            """, params=(business_id, old_jti))
    except PyJWTError:
        old_jti = None

    # Собираем список оставшихся аккаунтов исключая текущий
    remaining = await db_conn.execute_query("""
        SELECT account_type, account_id
        FROM auth.user_accounts
        WHERE main_user_id = $1 
            AND NOT (account_type = 'business' AND account_id = $2)
        ORDER BY created_at ASC
    """, params=(main_user, business_id),)

    try:
        pool = await db_conn.init_db_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():

                # Удаляем аккаунт mixlink
                await conn.execute("""
                    DELETE FROM mxr.mixlink WHERE owner_id = $1;
                """, business_id,)

                # Удаляем связь в user_accounts
                await conn.execute("""
                    DELETE FROM auth.user_accounts
                    WHERE main_user_id = $1 AND account_type = 'business' AND account_id = $2
                """, main_user, business_id,)

                # Отзываем refresh_tokens
                await conn.execute("""
                    UPDATE auth.refresh_tokens
                    SET revoked = TRUE
                    WHERE user_id = $1
                """, business_id,)

                # Удаляем бизнес аккаунт
                await conn.execute("""
                    DELETE FROM role.businesses WHERE business_id = $1;
                """, business_id,)

                # Сбрасываем флаг у пользователя
                await conn.execute("""
                    UPDATE role.users
                    SET is_business = FALSE, business_id = NULL, business_owner_name = NULL, business_owner_phone = NULL
                    WHERE business_id = $1;
                """, business_id,)

    except Exception as e:
        logging.error(f"Ошибка при удалении бизнес‑аккаунта {business_id}: {e}")
        raise HTTPException(status_code=500, detail="Не удалось удалить бизнес‑аккаунт")

    # Если остались аккаунты - переключаемся
    if remaining:
        next_role = remaining[0]["account_type"]
        next_id = remaining[0]["account_id"]
        return await _switch_role(current_user, refresh_token, next_role, next_id)
    
    # Иначе - очищаем куки и редиректим на авторизацию
    response = RedirectResponse(url="/business/login", status_code=302)
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    response.delete_cookie("role")

    return response
    
    
def business_profile(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/profile", response_class=HTMLResponse)
    async def get_business_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        is_owner = bool(current_user.get("mxr"))
        if_manager = bool(current_user.get("manager"))
        main_user_id = current_user["accounts"]["main_user"]
        personal_accounts = current_user.get("personal_accounts", [])
        business_accounts = current_user.get("business_accounts", [])

        status_name = "Компания"
        status_icon_url = "/common/images/default-avatar.svg"
        status_bg_color = "#CBAECE"
        status_text_color = "#1C1C1C"

        return templates.TemplateResponse("business-profile.html", {
            "request": request,
            "business_name": current_user.get("business_name"),
            "mxr": current_user.get("mxr"),
            "business_niche": current_user.get("business_niche") or "",
            "business_phone": current_user.get("business_phone"),
            "business_email": current_user.get("business_email"),
            "business_city": current_user.get("business_city"),
            "business_owner_name": current_user.get("business_owner_name"),
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or "/common/images/default-avatar.svg",
            
            "is_owner": is_owner,
            "if_manager": if_manager,
            
            "main_user_id": main_user_id,
            "personal_accounts": personal_accounts,
            "business_accounts": business_accounts,

            "business_owner_phone": current_user.get("business_owner_phone") or "",
            "has_business_owner": bool(current_user.get("business_owner_phone")),

            "status_name": status_name,           # например, "Владелец бизнеса"
            "status_icon_url": status_icon_url,   # URL до маленького логотипа
            "status_bg_color": status_bg_color,   # фон бейджа, например "#FFD700"
            "status_text_color": status_text_color, # цвет текста, например "#1C1C1C"
        })

    @business_router.get("/business/profile-data")
    async def get_business_profile_data(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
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
        request: Request,
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None)
    ):
        if current_user is None or current_user["active_role"] != "business":
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)
        
        # Получаем JTI из refresh_token
        try:
            payload = jwt.decode(refresh_token or "", os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM")])
            jti = payload.get("jti")
        except Exception:
            jti = None

        # Если есть JTI - отзываем его сразу
        if not jti:
            await revoke_refresh_token(jti)
        else:
            redirect_response = RedirectResponse(url="/business/login", status_code=302)
            redirect_response.delete_cookie("access_token")
            redirect_response.delete_cookie("refresh_token")
            redirect_response.delete_cookie("role")

            return redirect_response
        
        business_id = current_user["accounts"]["business"]

        # Если переключаться некуда - удаляем свою запись и отзыв токена
        pool = await db_conn.init_db_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():

                # Отзываем старый токен
                await revoke_refresh_token(jti)

                # Удаляем этот аккаунт из сессии
                await conn.execute("""
                    DELETE FROM auth.user_accounts
                    WHERE account_id = $1 AND session_jti = $2
                """, business_id, jti)

                # Проверяем, остался ли ещё кто-то в этой сессии
                rows = await conn.fetch("""
                    SELECT account_type, account_id
                    FROM auth.user_accounts
                    WHERE session_jti = $1
                    ORDER BY 
                        created_at ASC
                    LIMIT 1
                """, jti)

        
        # Если никого не осталось - полный logout
        if not rows:
            redirect_response = RedirectResponse(url="/login", status_code=302)
            redirect_response.delete_cookie("access_token")
            redirect_response.delete_cookie("refresh_token")
            redirect_response.delete_cookie("role")

            return redirect_response
        
        #  Подчищаем current_user
        next_role = rows[0]["account_type"]
        next_id = rows[0]["account_id"]

        # обновляем в памяти только на следующий бизнес
        current_user["business_accounts"] = [
            a for a in current_user["business_accounts"]
            if str(a["business_id"]) != str(business_id)
        ]
        current_user["accounts"]["business"] = str(next_id)

        return await _switch_role(current_user, refresh_token, next_role, next_id)


    @business_router.post("/business/delete")
    async def delete_business_account(
        request: Request, 
        response: Response,
        current_user: dict = Depends(get_current_entity), 
        refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)
        return await delete_business_account_logic(request, response, current_user, refresh_token)


    @business_router.get("/business/feedback", response_class=HTMLResponse)
    async def list_business_users(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or current_user["active_role"] != "business":
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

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
            
        if_manager = bool(manager)
        manager_fullname = manager.get("manager_fullname") or ""
        manager_whatsapp = manager.get("manager_whatsapp") or ""
        manager_telegram = manager.get("manager_telegram") or ""
        manager_phone = manager.get("manager_phone") or ""
        
        return templates.TemplateResponse("business-feedback.html", {
            "request": request, 
            "if_manager": if_manager,
            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone
        })