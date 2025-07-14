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
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_register_router(auth_router: APIRouter, templates, role: str) -> APIRouter:
    @auth_router.get(f"/{role}/register", response_class=HTMLResponse)
    async def get_register(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse(f"{role}_platform/register-{role}.html", {"request": request, "error": error})

    @auth_router.post(f"/{role}/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        email: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
    ):
        # Валидация данных: пароли, почта, номер телефона
        validator = AuthValidator(f"/{role}/register")
        for validate in (
            validator.validate_passwords_match,
            validator.validate_password,
            validator.validate_email,
            validator.validate_phone
        ):
            # Проверяем валидацию данных
            if validate == validator.validate_passwords_match:
                response = validate(request, password, confirm_password)
            elif validate == validator.validate_password:
                response = validate(request, password)
            elif validate == validator.validate_email:
                response = validate(request, email)
            else:
                response = validate(request, phone)
            if response:
                return response

        # Определяем таблицу для поиска (business или managers)
        table = "businesses" if role == "business" else "managers"
        # check_query = f"SELECT {role}_id FROM managers_and_businesses.{table} WHERE {role}_phone = $1;"
        existing = await db_conn.execute_query(f"""
            SELECT {role}_id FROM managers_and_businesses.{table} WHERE {role}_phone = $1;
        """, params=(phone,))
        if existing:
            error_msg = (
                "Бизнес с таким номером уже существует"
                if role == "business"
                else "Менеджер с таким номером уже существует"
            )
            request.session["error"] = error_msg
            return RedirectResponse(url=f"/{role}/register", status_code=303)

        # Добавляем mxr.kz/ к username пользователя
        mxr = f"{username}"

        # Генерируем токен и хэшируем пароль
        jti = str(uuid.uuid4())
        user_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        logger.debug(f"Для {phone} сгенерирован токен: {user_id} и хэширован пароль: {hashed_password}")

        # Генерируем токены доступа
        token_data = {"phone": phone, "role": role, "mxr": mxr, "user_id": user_id, "jti": jti}
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Вставка данных в базу данных
        if role == "business":
            insert_user_query = f"""
                INSERT INTO managers_and_businesses.businesses (role, manager, mxr, {role}_id, 
                {role}_name, {role}_phone, {role}_email, {role}_password)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                RETURNING id, role, manager, mxr, {role}_id, {role}_name, {role}_phone, {role}_email;
            """
            user_params = (role, None, mxr, user_id, username, phone, email, hashed_password)
        else:
            insert_user_query = f"""
                INSERT INTO managers_and_businesses.managers (role, {role}_id, {role}_name, {role}_phone, {role}_email, {role}_password)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id, role, {role}_id, {role}_name, {role}_phone, {role}_email;
            """
            user_params = (role, user_id, username, phone, email, hashed_password)
        
        # Получаем пул соединений
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    # Вставляем данные пользователя
                    result = await conn.fetch(insert_user_query, *user_params)
                    logger.info(f"Успешная регистрация: {role}_id={result[0].get(f'{role}_id')}, {role}_phone={phone}")
                    
                    # Сохраняем refresh-token
                    now = datetime.now(timezone.utc)
                    expires_at = now + timedelta(days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS")))
                    insert_token_query = """
                        INSERT INTO auth.refresh_tokens (jti, user_id, role, expires_at)
                        VALUES ($1, $2, $3, $4);
                    """
                    await conn.execute(insert_token_query, token_data.get("jti"), token_data.get("user_id"), token_data.get("role"), expires_at)
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url=f"/{role}/register", status_code=303)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url=f"/mxr", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token})
        return response
    
    return auth_router
