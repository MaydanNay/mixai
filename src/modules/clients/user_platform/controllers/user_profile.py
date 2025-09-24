import os
import jwt
import uuid
import logging
from jwt import PyJWTError
from pydantic import BaseModel
from passlib.context import CryptContext
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Form, Request, Response, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.clients.user_platform.controllers.switch_role import _switch_role
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.business_platform.controllers.business_profile import delete_business_account_logic

from datetime import datetime, timedelta, timezone
import hashlib, secrets
from src.modules.clients.common.services.mailer import send_recovery_email

DELETE_TOKEN_TTL = 3600

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SwitchPayload(BaseModel):
    id: uuid.UUID

async def delete_user_account_logic(
    response: Response, 
    current_user: dict, 
    refresh_token: str
):
    # Проверка и удаление самого личного аккаунта
    main_user = current_user["accounts"]["main_user"]
    user_id = current_user["accounts"]["user"]

    # Отзываем текущий refresh_token
    try:
        payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
        old_jti = payload.get("jti")
        if old_jti:
            await revoke_refresh_token(old_jti)
            await db_conn.execute_query("""
                DELETE FROM auth.user_accounts 
                WHERE account_id = $1 AND session_jti = $2
            """, params=(user_id, old_jti))
    except PyJWTError:
        old_jti = None

    # Собираем список оставшихся аккаунтов исключая текущий
    remaining = await db_conn.execute_query("""
        SELECT account_type, account_id
        FROM auth.user_accounts
        WHERE main_user_id = $1 AND NOT (account_type = 'user' AND account_id = $2)
        ORDER BY created_at ASC
    """, params=(main_user, user_id,))

    try:
        pool = await db_conn.init_db_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():

                # Удаляем страничку mixlink
                await conn.execute("""
                    DELETE FROM mxr.mixlink WHERE owner_id = $1
                """, user_id,)

                # Удаляем связь в user_accounts
                await conn.execute("""
                    DELETE FROM auth.user_accounts
                    WHERE main_user_id = $1 AND account_type = 'user' AND account_id = $2;
                """, main_user, user_id,)

                # Отзываем refresh_tokens
                await conn.execute("""
                    UPDATE auth.refresh_tokens
                    SET revoked = TRUE
                    WHERE user_id = $1
                """, user_id,)

                # Удаляем личный аккаунт
                await conn.execute("""
                    DELETE FROM role.users WHERE user_id = $1
                """, user_id,)

    except Exception as e:
        logging.error(f"Ошибка при удалении пользователя {user_id}: {e}")
        raise HTTPException(status_code=500, detail="Не удалось удалить аккаунт")

    # Если остались аккаунты - переключаемся
    if remaining:
        next_role = remaining[0]["account_type"]
        next_id = remaining[0]["account_id"]
        return await _switch_role(current_user, refresh_token, next_role, next_id)
    
    # Иначе - очищаем куки и редиректим на авторизацию
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    response.delete_cookie("role")

    return response



def user_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile", response_class=HTMLResponse)
    async def get_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        is_admin = current_user.get("is_admin")
        is_owner = bool(current_user.get("mxr"))
        main_user_id = current_user["accounts"]["main_user"]
        personal_accounts = current_user.get("personal_accounts", [])
        business_accounts = current_user.get("business_accounts", [])

        manager_fullname = current_user.get("manager_fullname")
        manager_whatsapp = current_user.get("manager_whatsapp")
        manager_telegram = current_user.get("manager_telegram")
        manager_phone = current_user.get("manager_phone") or current_user.get("user_phone")

        status_name = "Компания"
        status_icon_url = "/common/images/default-avatar.svg"
        status_bg_color = "#C688CD"
        status_text_color = "#1C1C1C"

        return templates.TemplateResponse("user-profile.html", {
            "request": request,
            "username": current_user.get("user_name"),
            "mxr": current_user.get("mxr"),
            "phone": current_user.get("user_phone"),
            "email": current_user.get("user_email"),
            "city": current_user.get("user_city"),
            "cover_image": current_user.get("user_profile_cover_image") or "",
            "avatar_image": current_user.get("user_profile_avatar_image") or "/common/images/default-avatar.svg",

            "is_owner": is_owner,
            "is_admin": is_admin,
            "is_manager": current_user.get("is_manager"),
            "is_business": current_user.get("is_business"),

            "main_user_id": main_user_id,
            "personal_accounts": personal_accounts,
            "business_accounts": business_accounts,
            
            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone,

            "status_name": status_name,           # например, "Владелец бизнеса"
            "status_icon_url": status_icon_url,   # URL до маленького логотипа
            "status_bg_color": status_bg_color,   # фон бейджа, например "#FFD700"
            "status_text_color": status_text_color, # цвет текста, например "#1C1C1C"
        })


    @user_router.get("/logout")
    async def logout(
        request: Request,
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)
            
        try:
            # Получаем JTI из refresh_token
            payload = jwt.decode(refresh_token or "", os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM")])
            jti = payload.get("jti")
        except Exception:
            jti = None

        if jti:
            # Если есть JTI - отзываем его сразу
            await revoke_refresh_token(jti)
        else:
            # Если нет JTI - просто чистим куки и редиректим на логин
            redirect_response = RedirectResponse(url="/login", status_code=302)
            redirect_response.delete_cookie("access_token")
            redirect_response.delete_cookie("refresh_token")
            redirect_response.delete_cookie("role")

            return redirect_response
    
        user_id = current_user["accounts"]["user"]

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
                """, user_id, jti)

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
    
        # Подчищаем current_user
        next_role = rows[0]["account_type"]
        next_id = rows[0]["account_id"]
        current_user["personal_accounts"] = [
            a for a in current_user["personal_accounts"]
            if str(a["user_id"]) != str(user_id)
        ]
        current_user["accounts"]["user"] = str(next_id)

        return await _switch_role(current_user, refresh_token, next_role, next_id)







    @user_router.post("/profile/switch-user")
    async def switch_to_user(
        payload: SwitchPayload,
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None)
    ):
        return await _switch_role(current_user, refresh_token, "user", payload.id)

    @user_router.post("/profile/switch-business")
    async def switch_to_business(
        payload: SwitchPayload,
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None)
    ):
        return await _switch_role(current_user, refresh_token, "business", payload.id)



    @user_router.post("/delete")
    async def delete_user_account(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity), 
        refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)
        return await delete_user_account_logic(request, response, current_user, refresh_token)

        
    @user_router.post("/account/delete/request")
    async def request_delete(
        request: Request,
        refresh_token: str = Cookie(None),
        current_user: dict = Depends(get_current_entity),
    ):
        """Запрос на удаление аккаунта, отправляет код на почту"""
        if not current_user or not current_user.get("active_role"):
            login_map = {
                "user": "/login", "business": "/business/login", 
            }
            login_url = login_map.get(role or "", "/login")
            request.session["error"] = {
                "/login": "Авторизуйтесь пожалуйста", "/business/login": "Авторизуйтесь как бизнес-аккаунт пожалуйста", 
            }[login_url]
            return RedirectResponse(url=login_url, status_code=303)
        role = current_user.get("active_role")

        # Проверка email
        if role == 'user':
            email = current_user.get("user_email")
            account_id = current_user["accounts"]["user"]
        elif role == 'business':
            email = current_user.get("business_email")
            account_id = current_user["accounts"]["business"]
        if not email or not account_id:
            return JSONResponse({"detail": "Вы не указали или не подтвердили свою почту в профиле"}, status_code=400)

        # Генерируем и хешируем 6-значный код
        token = f"{secrets.randbelow(10**6):06d}"
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(seconds=DELETE_TOKEN_TTL)

        # Удаляем старые
        await db_conn.execute_query("""
            DELETE FROM auth.account_delete_tokens 
            WHERE user_id=$1;
        """, params=(account_id,))

        # Сохраняем новый
        await db_conn.execute_query("""
            INSERT INTO auth.account_delete_tokens (
                user_id, token_hash, expires_at) 
            VALUES ($1,$2,$3);
        """, params=(account_id, token_hash, expires))

        # Отправляем письмо
        subject = "Код подтверждения удаления аккаунта"
        text = f"Ваш код для удаления аккаунта: {token}"
        html = f"""
                <html>
                    <body>
                        <p>Ваш код для удаления аккаунта: <b>{token}</b></p>
                        <p>Код действителен 1 час. Если вы не запрашивали сброс - просто проигнорируйте это письмо.</p>
                    </body>
                </html>
        """
        send_recovery_email(
            recipient_email=email,
            recovery_link="",
            subject=subject, 
            text=text, 
            html=html
        )

        # Маскируем email и показываем успех
        at = email.find("@")
        masked = (email[:3] + "****" + email[at:]) if at > 3 else ("****" + email[at:])

        return JSONResponse({"detail": "Код отправлен на вашу почту", "masked_message": f"Код отправлен на {masked}"}, status_code=200)

    @user_router.post("/account/delete/confirm")
    async def confirm_delete(
        request: Request,
        response: Response,
        code: str = Form(...),
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None),
    ):
        """Подтверждение удаления аккаунта по коду из письма"""
        if not current_user or not current_user.get("active_role"):
            login_map = {
                "user": "/login", "business": "/business/login", 
            }
            login_url = login_map.get(role or "", "/login")
            request.session["error"] = {
                "/login": "Авторизуйтесь пожалуйста", "/business/login": "Авторизуйтесь как бизнес-аккаунт пожалуйста", 
            }[login_url]
            return RedirectResponse(url=login_url, status_code=303)
        role = current_user.get("active_role")

        # Проверка email
        if role == 'user':
            account_id = current_user["accounts"]["user"]
        elif role == 'business':
            account_id = current_user["accounts"]["business"]
        if not account_id:
            return JSONResponse({"detail": "Произошла ошибка, попробуйте позже"}, status_code=400)

        # проверяем токен
        token_hash = hashlib.sha256(code.encode()).hexdigest()
        row = await db_conn.execute_query("""
            SELECT expires_at 
            FROM auth.account_delete_tokens 
            WHERE user_id = $1 AND token_hash = $2;
        """, params=(account_id, token_hash), fetch=True)
        if not row or row[0]["expires_at"] < datetime.now(timezone.utc):
            return templates.TemplateResponse("user-profile.html", {
                "request": request, "error": "Неверный или просроченный код"
            })

        # Удаляем запись токена, чтобы код был одноразовый
        await db_conn.execute_query("""
            DELETE FROM auth.account_delete_tokens 
            WHERE user_id = $1;
        """, params=(account_id,))
        
        if role == 'user':
            delete_account = await delete_user_account_logic(request, response, current_user, refresh_token)
        elif role == 'business':
            delete_account = await delete_business_account_logic(request, response, current_user, refresh_token)

        return delete_account