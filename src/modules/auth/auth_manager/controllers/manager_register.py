import os
import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def manager_register_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/manager/register", response_class=HTMLResponse)
    async def get_register(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("/register-manager.html", {"request": request, "error": error})

    @auth_router.post("/manager/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        # Валидация данных: пароли, номер телефона
        validator = AuthValidator("/manager/register")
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
        
        role = "manager"
        user_id = str(current_user.get("user_id"))
        user_phone = str(current_user.get("user_phone"))
        
        existing = await db_conn.execute_query("""
            SELECT manager_id FROM role.managers WHERE manager_phone = $1;
        """, params=(phone,))
        if existing:
            request.session["error"] = "Менеджер с таким номером уже существует"
            return RedirectResponse(url="/manager/register", status_code=303)

        # Генерируем токен и хэшируем пароль
        jti = str(uuid.uuid4())
        manager_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        logging.info(f"Для {phone} сгенерирован токен: {manager_id} и хэширован пароль: {hashed_password}")

        # Генерируем токены доступа
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": {
                "user": user_id,
                "business": None,
                "manager": manager_id,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Сохраняем refresh-token в БД
        try:
            await store_refresh_token(token_data)
        except Exception as e:
            request.session["error"] = f"Ошибка сохранения refresh_token: {str(e)}"
            return RedirectResponse(url="/manager/login", status_code=303)
        
        # Получаем пул соединений
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    # Вставляем данные пользователя
                    result = await conn.fetch("""
                        INSERT INTO role.managers (role, mxr, user_id, manager_id, manager_name, manager_phone, manager_password)
                        VALUES ($1, $2, $3, $4, $5, $6, $7)
                        RETURNING id, role, mxr, manager_id, manager_name, manager_phone;
                    """, role, mxr, user_id, manager_id, username, phone, hashed_password)
                    manager_id = result[0].get("manager_id")
                    logging.info(f"Успешная регистрация: manager_id={manager_id}, manager_phone={phone}")
                    
                    # Обновляем пользователя
                    await conn.execute("""
                        UPDATE role.users
                        SET is_manager = TRUE, manager_id = $1
                        WHERE user_phone = $2;
                    """, manager_id, user_phone)

                    # Создаем страничку на mixlink
                    await conn.fetch("""
                        INSERT INTO mxr.mixlink (role, mxr, user_id)
                        VALUES ($1, $2, $3)
                        RETURNING role, mxr, user_id;
                    """, role, mxr, manager_id)
        except Exception as e:
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/manager/register", status_code=303)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/manager/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response
    
    return auth_router
