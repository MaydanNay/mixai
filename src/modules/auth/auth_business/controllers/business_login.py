import os
import jwt
import uuid
import json
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Cookie, Form, Request, Depends
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, revoke_refresh_token, store_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def business_login_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/business/login", response_class=HTMLResponse)
    async def get_login(request: Request, main_user_id: str = None):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("login-business.html", {
            "request": request, "error": error, "main_user_id": main_user_id
        })

    @auth_router.post("/business/login")
    async def post_login(
        request: Request, 
        form_data: OAuth2PasswordRequestForm = Depends(), 
        main_user_id: str = Form(None),
        refresh_token: str = Cookie(None),
        current_user: dict | None = Depends(get_optional_entity)
    ):
        role = "business"
        business_phone = form_data.username
        business_password = form_data.password

        # Валидация паролей и номера телефона
        validator = AuthValidator("/business/login")
        resp = validator.validate_password(request, business_password)
        if resp: return resp
        resp = validator.validate_phone(request, business_phone)
        if resp: return resp

        # Находим бизнес по телефону
        result = await db_conn.execute_query("""
            SELECT * FROM role.businesses WHERE business_phone = $1;
        """, params=(business_phone,))
        if not result:
            request.session["error"] = "Бизнес с таким номером не зарегистрирован"
            return RedirectResponse(url="/business/login", status_code=303)
        biz = result[0]

        # Проверяем пароль
        stored_hash = biz["business_password"]
        if not pwd_context.verify(business_password, stored_hash):
            request.session["error"] = "Неверный пароль"
            return RedirectResponse(url="/business/login", status_code=303)

        # Извлекаем business_id и mxr из БД
        business_id = biz.get("business_id")
        mxr = biz.get("mxr", "mxr.kz/")
        if not business_id or not mxr:
            request.session["error"] = "Ошибка извлечения идентификатора пользователя"
            return RedirectResponse(url="/business/login", status_code=303)

        # Парсим JSONB manager-данные
        raw_mgr = biz.get("manager") or {}
        mgr = json.loads(raw_mgr) if isinstance(raw_mgr, str) else raw_mgr
        manager_id = mgr.get("manager_id")

        # # 1) декодим старый jti
        # old_jti = None
        # if refresh_token:
        #     try:
        #         old_jti = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM]).get("jti")
        #     except jwt.PyJWTError:
        #         pass

        # Устанавливаем главный user_id и session_jti
        if current_user:
            main_user_id = main_user_id or current_user["accounts"]["main_user"]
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

        # Получаем пул соединений
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    logging.info(f"Начинаем сохранение данных для business_id={business_id}, business_phone={business_phone}")

                    # Сохраняем refresh-токен
                    if not current_user:
                        await store_refresh_token(token_data)

                    # Сохраняем бизнес аккаунт
                    await conn.execute("""
                        INSERT INTO auth.user_accounts (
                            main_user_id, account_type, account_id, session_jti)
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                    """, main_user_id, role, business_id, session_jti)

                    # Сохраняем личный аккаунт если есть
                    if user_id:
                        await conn.execute("""
                            INSERT INTO auth.user_accounts(
                                main_user_id, account_type, account_id, session_jti)
                            VALUES ($1, 'user', $2, $3)
                            ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                        """, main_user_id, user_id, session_jti)

                    # # скопировать все связи user_accounts с old_jti → new_jti
                    # await conn.execute("""
                    #     INSERT INTO auth.user_accounts (
                    #         main_user_id, account_type, account_id, session_jti)
                    #     SELECT main_user_id, account_type, account_id, $1
                    #     FROM auth.user_accounts
                    #     WHERE session_jti = $2
                    #     ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING;
                    # """, payload.get("jti"), session_jti)
                
                    logging.info(f"Успешная авторизация: business_id={business_id}, business_phone={business_phone}")
        except Exception as e:
            logging.error(f"Ошибка в транзакции авторизации: {e}")
            request.session["error"] = f"Ошибка при входе: {str(e)}"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Устанавливаем куки и редирект
        request.session.pop("error", None)
        response = RedirectResponse(url="/business/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response