import os
import jwt
import json
import uuid
import logging
from passlib.context import CryptContext
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, Form

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def business_register_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/business/register", response_class=HTMLResponse)
    async def get_register(request: Request, main_user_id: str = None):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("register-business.html", {
            "request": request, "error": error, "main_user_id": main_user_id
        })
    
    @auth_router.post("/business/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        business_phone: str = Form(...),
        niche: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        refresh_token: str = Cookie(None),
        main_user_id: str | None = Form(None),
        current_user: dict | None = Depends(get_optional_entity)
    ):
        role = "business"
        mxr = username

        # Валидация паролей и номера телефона
        validator = AuthValidator("/business/register")
        resp = validator.validate_passwords_match(request, password, confirm_password)
        if resp: return resp
        resp = validator.validate_password(request, password)
        if resp: return resp
        resp = validator.validate_phone(request, business_phone)
        if resp: return resp
        
        # Проверяем свободен ли ник
        if await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(mxr,)):
            request.session["error"] = "Такой ник уже занят"
            return RedirectResponse(url="/business/register", status_code=303)
        
        # Проверяем свободен ли номер телефона
        if await db_conn.execute_query("""
            SELECT 1 FROM role.businesses WHERE business_phone = $1;
        """, params=(business_phone,)):
            request.session["error"] = "Бизнес с таким номером уже существует"
            return RedirectResponse(url="/business/register", status_code=303)

        # Если есть менеджер - собираем данные
        manager_id = None
        manager_data = {}
        if current_user and current_user.get("is_manager"):
            manager_id = current_user.get("manager_id")
            manager_data = {
                "manager_id": str(current_user.get("manager_id")),
                "manager_phone": current_user.get("manager_phone"),
            }
        manager_json = json.dumps(manager_data, default=str)

        # Генерируем business_id и хэшируем пароль
        business_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        
        # Устанавливаем главный user_id и session_jti
        if current_user:
            main_user_id = current_user["accounts"].get("main_user") or current_user["accounts"].get("user")
            user_id = current_user["accounts"].get("user")
            payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
            session_jti = payload.get("jti")
        else:
            main_user_id = main_user_id or business_id
            user_id = None
            session_jti = str(uuid.uuid4())

        # Генерируем токены доступа
        token_data = {
            "phone": business_phone,
            "mxr": mxr,
            "jti": session_jti,
            "active_role": role,
            "accounts": {
                "main_user": main_user_id,
                "user": user_id,
                "business": business_id,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        try:
            pool = await db_conn.init_db_pool()
            async with pool.acquire() as conn:
                async with conn.transaction():
                    logging.info(f"Начинаем сохранение данных для business_id={business_id}, business_phone={business_phone}")

                    # Сохраняем refresh-токен
                    if not current_user:
                        await store_refresh_token(token_data)

                    # Вставляем данные бизнеса
                    await conn.execute("""
                        INSERT INTO role.businesses (
                            role, manager_id, manager, mxr, business_id, business_name, business_phone, business_password, business_niche)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    """, role, manager_id, manager_json, mxr, business_id, username, business_phone, hashed_password, niche)

                    if manager_id:
                        new_biz = {
                            "business_id": business_id,
                            "business_name": username,
                            "business_phone":business_phone,
                            "business_niche": niche,
                            "business_avatar": None,
                            "businesses_profit": "0",
                            "manager": manager_data
                        }
                        await conn.execute("""
                            UPDATE role.users
                            SET businesses = CASE
                                    WHEN businesses IS NULL THEN $3::jsonb
                                    ELSE businesses || $3::jsonb
                                END
                            WHERE user_id = $1 AND manager_id = $2
                        """, user_id, manager_id, json.dumps([ new_biz ], default=str),)

                    # Фиксируем связь main_user - этот бизнес
                    await conn.execute("""
                        INSERT INTO auth.user_accounts (
                            main_user_id, account_type, account_id, session_jti) 
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                    """, main_user_id, role, business_id, session_jti)

                    # Фиксируем связь main_user - этот user
                    if user_id:
                        await conn.execute("""
                            INSERT INTO auth.user_accounts (
                                main_user_id, account_type, account_id, session_jti) 
                            VALUES ($1, 'user', $2, $3)
                            ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                        """, main_user_id, user_id, session_jti)

                    # Создаем страничку на mixlink
                    await conn.execute("""
                        INSERT INTO mxr.mixlink (role, mxr, user_id)
                        VALUES ($1, $2, $3)
                        ON CONFLICT (mxr) DO NOTHING;
                    """, role, mxr, business_id)

                    logging.info(f"Успешная регистрация: business_id={business_id}, business_phone={business_phone}")
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/business/register", status_code=303)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/business/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response