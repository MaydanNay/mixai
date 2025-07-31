import os
import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Request, Form
from datetime import datetime, timezone, timedelta
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_users.utils.user_verification import create_access_token, create_refresh_token, store_refresh_token

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def user_register_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/register", response_class=HTMLResponse)
    async def get_register(request: Request):
        error = request.session.pop("error", None)

        return templates.TemplateResponse("user-register.html", {"request": request, "error": error})

    @auth_router.post("/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
    ):
        # Валидация данных: пароли, номер телефона
        validator = AuthValidator("/register")
        for validate in (
            validator.validate_passwords_match,
            validator.validate_password,
            validator.validate_phone
        ):
            # Проверяем валидацию данных
            if validate == validator.validate_passwords_match:
                response = validate(request, password, confirm_password)
            elif validate == validator.validate_password:
                response = validate(request, password)
            else:
                response = validate(request, phone)
            if response:
                return response

        # Проверяем свободен ли ник
        mxr = {username}
        exists = await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(mxr,))
        if exists:
            request.session["error"] = "Такой ник уже занят"
            return RedirectResponse(url="/manager/register", status_code=303)
        
        role = "user"

        # Определяем таблицу для поиска
        existing = await db_conn.execute_query("""
            SELECT user_id FROM role.users WHERE user_phone = $1;
        """, params=(phone,))
        if existing:
            request.session["error"] = "Пользователь с таким номером уже существует"
            return RedirectResponse(url=f"/register", status_code=303)

        # Генерируем токен и хэшируем пароль
        jti = str(uuid.uuid4())
        user_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)

        # Генерируем токены доступа
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": {
                "user": user_id,
                "business": None,
                "manager": None,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Сохраняем refresh-token в БД
        try:
            await store_refresh_token(token_data)
        except Exception as e:
            request.session["error"] = f"Ошибка сохранения refresh_token: {str(e)}"
            return RedirectResponse(url="/login", status_code=303)
        
        # Получаем пул соединений
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    result = await conn.fetch("""
                        INSERT INTO role.users (
                            role, mxr, user_id, user_name, user_phone, user_password)
                        VALUES ($1, $2, $3, $4, $5, $6)
                        RETURNING id, role, mxr, user_id, user_name, user_phone;
                    """, role, mxr, user_id, username, phone, hashed_password)
                    logger.info(f"Успешная регистрация: user_id={result[0].get('user_id')}, user_phone={phone}")
                    
                    await conn.fetch("""
                        INSERT INTO mxr.mixlink (role, mxr, user_id)
                        VALUES ($1, $2, $3)
                        RETURNING role, mxr, user_id;
                    """, role, mxr, user_id)
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/register", status_code=303)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response
    
    return auth_router
