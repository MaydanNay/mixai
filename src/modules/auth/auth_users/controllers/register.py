import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

logger = logging.getLogger(__name__)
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
    ):
        validator = AuthValidator("/register")

        # Валидация паролей
        resp = validator.validate_passwords_match(request, password, confirm_password)
        if resp: return resp
        resp = validator.validate_password(request, password)
        if resp: return resp

        # Валидация номера телефона
        resp = validator.validate_phone(request, phone)
        if resp: return resp

        # Проверяем свободен ли ник
        mxr = username
        exists = await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(mxr,))
        if exists:
            request.session["error"] = "Такой ник уже занят"
            return RedirectResponse(url="/register", status_code=303)
        
        role = "user"

        # Определяем таблицу для поиска
        existing = await db_conn.execute_query("""
            SELECT user_id FROM role.users WHERE user_phone = $1;
        """, params=(phone,))
        if existing:
            request.session["error"] = "Пользователь с таким номером уже существует"
            return RedirectResponse(url=f"/register", status_code=303)

        # Генерируем токен и хэшируем пароль
        user_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        
        # Устанавливаем главный user_id
        if not main_user_id:
            main_user_id = user_id

        # Генерируем токены доступа
        jti = str(uuid.uuid4())
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": {
                "main_user": main_user_id,
                "user": user_id,
                "business": None,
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
                    await conn.execute("""
                        INSERT INTO role.users (
                            role, mxr, user_id, user_name, user_phone, user_password)
                        VALUES ($1, $2, $3, $4, $5, $6)
                    """, role, mxr, user_id, username, phone, hashed_password)

                    # Фиксируем связь main_user → этот user
                    await conn.execute("""
                        INSERT INTO auth.user_accounts(
                            main_user_id, account_type, account_id) 
                        VALUES ($1, 'user', $2)
                    """, main_user_id, user_id)

                    logger.info(f"Успешная регистрация: user_id={user_id}, user_phone={phone}")

                    await conn.execute("""
                        UPDATE role.businesses
                        SET user_id = $1
                        WHERE business_owner_phone = $2 AND user_id IS NULL
                    """, user_id, phone)

                    # Если бизнес-аккаунт «подхватился» автоматически, тоже сохраняем связь
                    biz_rows = await conn.fetch("""
                        SELECT business_id FROM role.businesses WHERE user_id = $1
                    """, user_id)
                    for br in biz_rows:
                        await conn.execute("""
                            INSERT INTO auth.user_accounts(
                                main_user_id, account_type, account_id) 
                            VALUES ($1, 'business', $2)
                        """, main_user_id, br["business_id"])
                    
                    await conn.execute("""
                        INSERT INTO mxr.mixlink (role, mxr, user_id)
                        VALUES ($1, $2, $3)
                    """, role, mxr, user_id)
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/register", status_code=303)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response
    