import os
import jwt
import uuid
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

def user_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile", response_class=HTMLResponse)
    async def get_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        is_owner = bool(current_user.get("mxr"))
        is_admin = current_user.get("is_admin")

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
                    "is_current": current_user["active_role"] == "user"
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
                    "is_current": current_user["active_role"] == "business"
                })

        manager_fullname = current_user.get("manager_fullname") or "Укажите ваше ФИО"
        manager_whatsapp = current_user.get("manager_whatsapp") or "Укажите ваш whatsapp"
        manager_telegram = current_user.get("manager_telegram") or "Укажите ваш telegram"
        manager_phone = current_user.get("manager_phone") or current_user.get("user_phone")

        return templates.TemplateResponse("user-profile.html", {
            "request": request,
            "username": current_user.get("user_name") or "Укажите ваше имя",
            "mxr": current_user.get("mxr") or "mxr.kz/",
            "phone": current_user.get("user_phone") or "Укажите ваш номер телефона",
            "email": current_user.get("user_email") or "Укажите вашу почту",
            "city": current_user.get("user_city") or "Укажите ваш город",
            "cover_image": current_user.get("user_profile_cover_image") or "",
            "avatar_image": current_user.get("user_profile_avatar_image") or "/common/images/default-avatar.svg",

            "is_owner": is_owner,
            "is_admin": is_admin,
            "is_manager": current_user.get("is_manager"),
            "is_business": current_user.get("is_business"),

            "personal_accounts": personal_accounts,
            "business_accounts": business_accounts,
            
            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone
        })


    @user_router.get("/logout")
    async def logout(response: Response, current_refresh_token: str = Cookie(None)):
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass
            
        redirect_response = RedirectResponse(url="/login", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")

        return redirect_response

    @user_router.post("/delete")
    async def delete_user_account(
        request: Request, current_user: dict = Depends(get_current_entity), current_refresh_token: str = Cookie(None)
    ):
        # Проверяем аутентификацию
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

        user_id = current_user.get("user_id")
        if not user_id:
            raise HTTPException(status_code=400, detail="Нет данных для удаления аккаунта")

        # Отзываем refresh‑токен
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass

        # Удаляем пользователя из БД
        try:
            await db_conn.execute_query("""
                DELETE FROM role.users WHERE user_id = $1;
            """, params=(user_id,), fetch=False)

            # Удаляем аккаунт mixlink
            await db_conn.execute_query("""
                DELETE FROM mxr.mixlink WHERE user_id = $1;
            """, params=(user_id,), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при удалении пользователя {user_id}: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить аккаунт")

        # Чистим куки и редиректим на главную или на страницу регистрации
        response = RedirectResponse(url="/", status_code=302)
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

        return response

    @user_router.post("/profile/switch-user")
    async def switch_to_user(
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_entity),
    current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

        # Убедимся, что у пользователя вообще есть личный аккаунт
        if not current_user["accounts"].get("user"):
            request.session["error"] = "У вас нет личного‑аккаунта"
            return RedirectResponse(url="/profile", status_code=302)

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
                SELECT * FROM role.businesses WHERE business_id = $1;
            """, params=(business_id,),)
        except Exception as e:
            logging.error(f"Ошибка при получении данных для role={role}, phone={phone}: {e}")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        row = rows[0]
        mxr = row.get("mxr")
        phone = row.get("business_owner_phone")

        token_data = {
            "phone": current_user["user_phone"],
            "mxr": current_user["mxr"],
            "jti": new_jti,
            "active_role": role,
            "accounts": current_user["accounts"]
        }

        # Сгенерируем новые токены
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Сохраним refresh в БД
        await store_refresh_token(token_data)

        # Установим куки и редирект
        response = RedirectResponse(url="/business/profile", status_code=302)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return RedirectResponse(url="/profile", status_code=302)


    @user_router.post("/profile/switch-business")
    async def switch_to_business(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

        # Убедимся, что у пользователя вообще есть бизнес-аккаунт
        if not current_user.get("is_business"):
            request.session["error"] = "У вас нет бизнес‑аккаунта"
            return RedirectResponse(url="/profile", status_code=302)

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
        role = "business"
        new_jti = str(uuid.uuid4())
        user_id = current_user.get("user_id")
        manager_id = current_user.get("manager_id")
        business_id = current_user.get("business_id")

        try:
            rows = await db_conn.execute_query("""
                SELECT * FROM role.businesses WHERE business_id = $1;
            """, params=(business_id,),)
        except Exception as e:
            logging.error(f"Ошибка при получении данных для role={role}, phone={phone}: {e}")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        row = rows[0]
        mxr = row.get("mxr")
        phone = row.get("business_owner_phone")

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
        response = RedirectResponse(url="/business/profile", status_code=302)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response
    
    @user_router.post("/profile/switch-manager")
    async def switch_to_business(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

        # Убедимся, что у пользователя вообще есть бизнес-аккаунт
        if not current_user.get("is_manager"):
            request.session["error"] = "У вас нет аккаунт менеджера"
            return RedirectResponse(url="/profile", status_code=302)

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
        role = "manager"
        new_jti = str(uuid.uuid4())
        user_id = current_user.get("user_id")
        manager_id = current_user.get("manager_id")
        business_id = current_user.get("business_id")

        try:
            rows = await db_conn.execute_query("""
                SELECT * FROM role.managers WHERE manager_id = $1;
            """, params=(manager_id,),)
        except Exception as e:
            logging.error(f"Ошибка при получении данных для role={role}, phone={phone}: {e}")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        row = rows[0]
        mxr = row.get("mxr")
        phone = row.get("manager_phone")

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
        response = RedirectResponse(url="/manager/profile", status_code=302)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response