import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.utils.cookie_utils import set_cookies
from src.modules.auth.utils.auth_validators import AuthValidator
from src.modules.auth.utils.token_security import create_access_token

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
        check_query = f"SELECT id FROM managers_and_businesses.{table} WHERE phone = $1;"
        existing = await db_conn.execute_query(check_query, params=(phone,))
        if existing:
            error_msg = (
                "Бизнес с таким номером уже существует"
                if role == "business"
                else "Менеджер с таким номером уже существует"
            )
            request.session["error"] = error_msg
            return RedirectResponse(url=f"/{role}/register", status_code=303)

        # Генерация токена и хэширование пароля
        unique_token = str(uuid.uuid4())
        access_token = create_access_token(data={"sub": phone, "role": role, "user_id": unique_token, "jti": unique_token})
        logger.debug(f"Сгенерирован уникальный токен: {unique_token} для phone={phone}")
        hashed_password = pwd_context.hash(password)

        if role == "business":
            insert_query = """
                INSERT INTO managers_and_businesses.businesses (manager, user_id, role, username, phone, email, password)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                RETURNING id, manager, user_id, role, username, email, phone;
            """
            params = (None, unique_token, role, username, phone, email, hashed_password)
        else:
            insert_query = """
                INSERT INTO managers_and_businesses.managers (user_id, role, username, phone, email, password)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id, user_id, role, username, email, phone;
            """
            params = (unique_token, role, username, phone, email, hashed_password)

        try:
            result = await db_conn.execute_query(insert_query, params=params)
            logger.info(f"Успешная регистрация: user_id={result[0].get('user_id')}, phone={phone}")
        except Exception as e:
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url=f"/{role}/register", status_code=303)

        response = RedirectResponse(url=f"/{role}/dashboard", status_code=303)
        await set_cookies(response, {"access_token": access_token})
        
        return response

    return auth_router
