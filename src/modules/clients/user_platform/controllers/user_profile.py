import os
import jwt
import uuid
import logging
from jwt import PyJWTError
from pydantic import BaseModel
from passlib.context import CryptContext
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Form, Request, Response, HTTPException, status

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import (
    revoke_refresh_token,
    create_access_token,
    create_refresh_token,
    store_refresh_token
)

from datetime import datetime, timedelta, timezone
import hashlib, secrets
from src.modules.clients.common.services.mailer import send_recovery_email

DELETE_TOKEN_TTL = 3600  # 1 час


# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SwitchPayload(BaseModel):
    id: uuid.UUID

async def _switch_role(
    current_user: dict,
    refresh_token: str,
    new_role: str,
    new_id: uuid.UUID,
):
    if current_user is None or not current_user["accounts"].get(new_role):
        logging.warning(f"❌ Нет доступа к роли {new_role} у current_user.accounts={current_user.get('accounts')}")
        raise HTTPException(status_code=403, detail="Нет доступа к роли")
    
    try:
        logging.info(f"\n\n\n▶️ Начало _switch_role: new_role={new_role}, new_id={new_id}\n\n\n")

        # Отзываем старый refresh-токен
        try:
            payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
            old_jti = payload.get("jti")
            if old_jti:
                await revoke_refresh_token(old_jti)
        except Exception as e:
            logging.warning(f"⚠️ Ошибка при отзыве старого токена: {e}")
        except PyJWTError:
            pass

        # Формируем payload и URL редиректа
        if new_role == 'user':
            row = await db_conn.execute_query("""
                SELECT user_phone, mxr FROM role.users WHERE user_id = $1
            """, params=(new_id,))
            if not row:
                raise HTTPException(status_code=404, detail="Пользователь не найден")
            phone = row[0].get('user_phone')
            mxr = row[0].get('mxr') or current_user.get("mxr")
            redirect_url = '/profile'

        elif new_role == 'business':
            biz_id = str(new_id)
            allowed = { str(b["business_id"]) for b in current_user.get("business_accounts", []) }
            if biz_id not in allowed:
                logging.warning(f"❌ Пользователь не имеет доступа к бизнес аккаунту {biz_id}, доступные: {allowed}")
                raise HTTPException(status_code=403, detail="Нет доступа к этому бизнес аккаунту")
            
            row = await db_conn.execute_query("""
                SELECT business_phone, mxr FROM role.businesses WHERE business_id = $1
            """, params=(biz_id,))
            if not row:
                raise HTTPException(status_code=404, detail="Бизнес аккаунт не найден")
            phone = row[0].get("business_phone")
            mxr = row[0].get("mxr") or current_user.get('mxr')
            redirect_url = '/business/profile'

        logging.info(f"\n\n\nℹ️ Считали из БД: phone={phone}, mxr={mxr}, redirect_url={redirect_url}\n\n\n")

        # Скопировать старый словарь и обновить нужный ключ
        new_accounts = dict(current_user["accounts"])
        new_accounts[new_role] = str(new_id) 

        # Генерим и сохраняем новые токены
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": str(uuid.uuid4()),
            "active_role": new_role,
            "accounts": new_accounts,
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        await store_refresh_token(token_data)

        # Дублируем user_accounts под новый session_jti
        new_jti = token_data["jti"]
        main_user = current_user["accounts"]["main_user"]
        for acct in current_user.get("personal_accounts", []) + current_user.get("business_accounts", []):
            acct_type = 'user' if 'user_id' in acct else 'business'
            acct_id = acct.get('user_id') or acct.get('business_id')
            await db_conn.execute_query("""
                INSERT INTO auth.user_accounts(
                    main_user_id, account_type, account_id, session_jti)
                VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING;
            """, params=(main_user, acct_type, acct_id, new_jti))

        logging.info("\n\n\n✅ Сгенерированы и сохранены новые токены\n\n\n")

        # Возвращаем редирект с куками
        response = RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": new_role})

        logging.info(f"🔀 Успешно переключились на {new_role}, редиректим на {redirect_url}")
        return response
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"💥 Неожиданная ошибка в _switch_role: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера")

def user_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile", response_class=HTMLResponse)
    async def get_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        is_owner = bool(current_user.get("mxr"))
        is_admin = current_user.get("is_admin")
        main_user_id = current_user["accounts"]["main_user"]
        personal_accounts = current_user.get("personal_accounts", [])
        business_accounts = current_user.get("business_accounts", [])

        manager_fullname = current_user.get("manager_fullname") or "Укажите ваше ФИО"
        manager_whatsapp = current_user.get("manager_whatsapp") or "Укажите ваш whatsapp"
        manager_telegram = current_user.get("manager_telegram") or "Укажите ваш telegram"
        manager_phone = current_user.get("manager_phone") or current_user.get("user_phone")

        return templates.TemplateResponse("user-profile.html", {
            "request": request,
            "username": current_user.get("user_name") or "Укажите имя",
            "mxr": current_user.get("mxr") or "mxr.kz/",
            "phone": current_user.get("user_phone") or "Укажите номер телефона",
            "email": current_user.get("user_email") or "Укажите почту",
            "city": current_user.get("user_city") or "Укажите город",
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
            "manager_phone": manager_phone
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
            
        # Получаем JTI из refresh_token
        try:
            payload = jwt.decode(refresh_token or "", os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM")])
            jti = payload.get("jti")
        except Exception:
            jti = None

        # Если есть JTI - отзываем его сразу
        if jti:
            await revoke_refresh_token(jti)
        else:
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
                    ORDER BY created_at ASC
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
                        DELETE FROM mxr.mixlink WHERE user_id = $1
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

    async def delete_user_account_logic(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity), 
        refresh_token: str = Cookie(None)
    ):
        """Логика удаления аккаунта"""
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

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
                        DELETE FROM mxr.mixlink WHERE user_id = $1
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
        
    @user_router.post("/delete/request")
    async def request_delete(
        request: Request,
        current_user: dict = Depends(get_current_entity),
    ):
        """Запрос на удаление аккаунта, отправляет код на почту"""
        if current_user is None:
            raise HTTPException(status_code=401, detail="Не авторизован")
        
        email = current_user.get("email")
        if not email:
            return templates.TemplateResponse("user-profile.html", {
                "request": request, "error": "У вас не указан e-mail. Пожалуйста, добавьте его в профиле."
            })

        user_id = current_user["accounts"]["user"]

        # Генерируем и хешируем 6-значный код
        token = f"{secrets.randbelow(10**6):06d}"
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(seconds=DELETE_TOKEN_TTL)

        # Удаляем старые
        await db_conn.execute_query("""
            DELETE FROM auth.account_delete_tokens 
            WHERE user_id=$1;
        """, params=(user_id,))

        # Сохраняем новый
        await db_conn.execute_query("""
            INSERT INTO auth.account_delete_tokens (
                user_id, token_hash, expires_at) 
            VALUES ($1,$2,$3);
        """, params=(user_id, token_hash, expires))

        # Отправляем письмо
        email = current_user["email"]  # или вытянуть из БД, как в вашем коде
        send_recovery_email(
            recipient_email=email,
            recovery_link=f"Ваш код для удаления аккаунта: {token}"
        )
        return JSONResponse({"detail": "Код отправлен на вашу почту"}, status_code=200)

    @user_router.post("/delete/confirm")
    async def confirm_delete(
        request: Request,
        response: Response,
        code: str = Form(...),
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None),
    ):
        """Подтверждение удаления аккаунта по коду из письма"""
        if current_user is None:
            raise HTTPException(status_code=401, detail="Не авторизован")
        user_id = current_user["accounts"]["user"]

        # проверяем токен
        token_hash = hashlib.sha256(code.encode()).hexdigest()
        row = await db_conn.execute_query("""
            SELECT expires_at FROM auth.account_delete_tokens WHERE user_id=$1 AND token_hash=$2;
        """, params=(user_id, token_hash), fetch=True)
        if not row or row[0]["expires_at"] < datetime.now(timezone.utc):
            return templates.TemplateResponse("user-profile.html", {
                "request": request, "error": "Неверный или просроченный код"
            })

        # Удаляем запись токена, чтобы код был одноразовый
        await db_conn.execute_query("""
            DELETE FROM auth.account_delete_tokens WHERE user_id=$1;
        """, params=(user_id,))
        
        # удаляем токен и запускаем логику удаления
        await delete_user_account_logic(request, response, current_user, refresh_token)

        return response