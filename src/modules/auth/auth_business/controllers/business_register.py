import json
import os
import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Depends, Request, Form
from datetime import datetime, timezone, timedelta
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def business_register_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/business/register", response_class=HTMLResponse)
    async def get_register(request: Request):
        error = request.session.pop("error", None)

        return templates.TemplateResponse("register-business.html", {"request": request, "error": error})
    
    @auth_router.post("/business/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        owner_phone: str = Form(...),
        niche: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        # Валидация данных: пароли, номер телефона
        validator = AuthValidator("/business/register")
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
                response = validate(request, owner_phone)
            if response:
                return response

        # Проверяем свободен ли ник
        mxr = username
        exists = await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(mxr,))
        if exists:
            request.session["error"] = "Такой ник уже занят"
            return RedirectResponse(url="/business/register", status_code=303)
        
        manager = {}
        # if current_user and current_user.get("role") == "manager":
        #     manager = {
        #         "manager_id": current_user["manager_id"],
        #         "manager_name": current_user["manager_name"],
        #     }

        manager_json = json.dumps(manager)
        role = "business"
        rows = await db_conn.execute_query("""
            SELECT user_id, user_name FROM role.users WHERE user_phone = $1;
        """, params=(owner_phone,))
        if not rows:
            request.session["error"] = "Вы ввели не ваш номер телефона"
            return RedirectResponse(url="/business/register", status_code=303)
        
        first = rows[0]
        user_id = first["user_id"]
        user_name = first["user_name"]

        existing = await db_conn.execute_query("""
            SELECT business_id FROM role.businesses WHERE business_phone = $1;
        """, params=(owner_phone,))
        if existing:
            request.session["error"] = "Бизнес с таким номером уже существует"
            return RedirectResponse(url="/business/register", status_code=303)

        # Генерируем токен и хэшируем пароль
        jti = str(uuid.uuid4())
        business_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        logging.debug(f"Для {owner_phone} сгенерирован токен: {business_id} и хэширован пароль: {hashed_password}")

        # Генерируем токены доступа
        token_data = {
            "phone": owner_phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": {
                "user": None,
                "business": business_id,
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
            return RedirectResponse(url="/business/register", status_code=303)
        
        # Получаем пул соединений
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    # Вставляем данные пользователя
                    result = await conn.fetch("""
                        INSERT INTO role.businesses 
                            (role, manager, mxr, user_id, business_owner_name, business_owner_phone, business_id, business_name, business_phone, business_password, business_niche)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                        RETURNING id, role, manager, mxr, business_id, business_name, business_phone;
                    """, role, manager_json, mxr, user_id, user_name, owner_phone, business_id, username, owner_phone, hashed_password, niche)
                    business_id = result[0].get('business_id')
                    logging.info(f"Успешная регистрация: business_id={business_id}, business_phone={owner_phone}")
                    
                    # Обновляем пользователя
                    await conn.execute("""
                        UPDATE role.users
                        SET is_business = TRUE, business_id = $1
                        WHERE user_phone = $2;
                    """, business_id, owner_phone)

                    # Создаем страничку на mixlink
                    await conn.fetch("""
                        INSERT INTO mxr.mixlink (role, mxr, user_id)
                        VALUES ($1, $2, $3)
                    """, role, mxr, business_id)
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/business/register", status_code=303)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/business/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response
    
    return auth_router
