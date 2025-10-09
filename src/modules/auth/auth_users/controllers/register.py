import os
import jwt
import uuid
import logging
from passlib.context import CryptContext
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, Form

from src.database.db_connection import db_conn
from src.modules.auth.utils.normalize import normalize_phone
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def user_register_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/register", response_class=HTMLResponse)
    async def get_register(request: Request, main_user_id: str = None):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("user-register.html", {"request": request, "error": error, "main_user_id": main_user_id})

    @auth_router.post("/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        main_user_id: str = Form(None),
        refresh_token: str = Cookie(None),
        current_user: dict | None = Depends(get_optional_entity)
    ):
        role = "user"
        mxr = username

        # Валидация паролей и номера телефона
        validator = AuthValidator("/register")
        resp = validator.validate_passwords_match(request, password, confirm_password)
        if resp: return resp
        resp = validator.validate_password(request, password)
        if resp: return resp
        resp = validator.validate_phone(request, phone)
        if resp: return resp

        # Нормализуем номер телефона
        # normalized_phone = normalize_phone(phone)

        # # Проверяем whitelist
        # if not await db_conn.execute_query("""
        #     SELECT 1 FROM role.demo_access_numbers 
        #     WHERE phone = $1 AND allowed = TRUE
        # """, params=(normalized_phone,)):
        #     request.session["error"] = "У вас нет доступа."
        #     return RedirectResponse(url="/business/register", status_code=303)

        # Проверяем свободен ли ник
        if await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(mxr,)):
            request.session["error"] = "Такой ник уже занят"
            return RedirectResponse(url="/register", status_code=303)

        # Проверяем свободен ли номер телефона
        if await db_conn.execute_query("""
            SELECT 1 FROM role.users WHERE user_phone = $1;
        """, params=(phone,)):
            request.session["error"] = "Пользователь с таким номером уже существует"
            return RedirectResponse(url=f"/register", status_code=303)

        # Хэшируем пароль
        biz_from_rows = None
        user_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        
        # Ищем «заготовку» бизнес аккаунта
        rows_biz = await db_conn.execute_query("""
            SELECT user_id, business_id
            FROM role.users
            WHERE business_owner_phone = $1
        """, params=(phone,),)
        if rows_biz:
            user_id = rows_biz[0].get("user_id")
            biz_from_rows = rows_biz[0]["business_id"]

        # Устанавливаем главный user_id и session_jti
        if current_user:
            main_user_id = main_user_id or current_user["accounts"]["main_user"]
            business_id = current_user["accounts"].get("business") or biz_from_rows
            payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
            session_jti = payload.get("jti")
        else:
            main_user_id = main_user_id or user_id
            business_id = biz_from_rows
            session_jti = str(uuid.uuid4())

        # Генерируем токены доступа
        token_data = {
            "phone": phone,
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
                    logging.info(f"Начинаем сохранение данных для user_id={user_id}, user_phone={phone}")

                    # Сохраняем refresh-токен
                    if not current_user:
                        await store_refresh_token(token_data)

                    # Добавляем данные пользователя
                    if rows_biz:
                        await conn.execute("""
                            UPDATE role.users
                            SET role = $3, mxr = $4, user_name = $5, user_phone = $6, user_password = $7
                            WHERE user_id = $1 AND business_id = $2
                        """, user_id, biz_from_rows, role, mxr, username, phone, hashed_password,)

                        # Фиксируем связь main_user → business этого user
                        await conn.execute("""
                            INSERT INTO auth.user_accounts (
                                main_user_id, account_type, account_id, session_jti) 
                            VALUES ($1, 'business', $2, $3)
                            ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                        """, main_user_id, biz_from_rows, session_jti)
                    else:
                        await conn.execute("""
                            INSERT INTO role.users (
                                role, mxr, user_id, user_name, user_phone, user_password)
                            VALUES ($1, $2, $3, $4, $5, $6)
                        """, role, mxr, user_id, username, phone, hashed_password,)

                    # Фиксируем связь main_user → этот user
                    await conn.execute("""
                        INSERT INTO auth.user_accounts (
                            main_user_id, account_type, account_id, session_jti) 
                        VALUES($1, $2, $3, $4)
                        ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                    """, main_user_id, role, user_id, session_jti)
                    
                    # Создаем страничку на mixlink
                    await conn.execute("""
                        INSERT INTO mxr.mixlink (role, mxr, owner_id)
                        VALUES ($1, $2, $3)
                        ON CONFLICT (mxr) DO NOTHING;
                    """, role, mxr, user_id)

                    logging.info(f"Успешная регистрация: user_id={user_id}, user_phone={phone}")
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/register", status_code=303)
        
        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response
    