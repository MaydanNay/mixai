import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Form, Request, Depends
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token, revoke_refresh_token

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def user_login_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/login", response_class=HTMLResponse)
    async def get_login(request: Request, main_user_id: str = None):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("user-login.html", {
            "request": request, "error": error, "main_user_id": main_user_id
        })

    @auth_router.post("/login")
    async def post_login(
        request: Request, 
        form_data: OAuth2PasswordRequestForm = Depends(), 
        main_user_id: str = Form(None),
        current_user: dict | None = Depends(get_optional_entity)
    ):
        role = "user"
        phone = form_data.username
        password = form_data.password

        # Валидация паролей и номера телефона
        validator = AuthValidator("/login")
        resp = validator.validate_password(request, password)
        if resp: return resp
        resp = validator.validate_phone(request, phone)
        if resp: return resp

        # Находим пользователя по телефону
        result = await db_conn.execute_query("""
            SELECT * FROM role.users WHERE user_phone = $1;
        """, params=(phone,))
        if not result:
            request.session["error"] = "Пользователь с таким номером не зарегистрирован"
            return RedirectResponse(url="/login", status_code=303)
        user = result[0]

        # Проверяем пароль
        stored_hash = user["user_password"]
        if not pwd_context.verify(password, stored_hash):
            request.session["error"] = "Неверный пароль"
            return RedirectResponse(url="/login", status_code=303)

        # Извлекаем user_id и mxr из БД
        user_id = user.get("user_id")
        mxr = user.get("mxr", "mxr.kz/")
        if not user_id or not mxr:
            request.session["error"] = "Ошибка извлечения идентификатора пользователя"
            return RedirectResponse(url="/login", status_code=303)

        # Отзываем все старые refresh-токены этого пользователя
        old_rows = await db_conn.execute_query("""
            SELECT jti FROM auth.refresh_tokens WHERE user_id = $1 AND revoked = FALSE;
        """, params=(user_id,),)
        for row in old_rows:
            await revoke_refresh_token(row["jti"])

        # Подхватываем бизнес аккаунт если есть
        biz_from_rows = None
        if user.get("is_business"):
            biz_from_rows = user.get("business_id")

        # Устанавливаем главный user_id
        if current_user:
            main_user_id = main_user_id or current_user["accounts"]["main_user"]
            business_id = current_user["accounts"].get("business") or biz_from_rows
        else:
            main_user_id = main_user_id or user_id
            business_id = biz_from_rows

        # Сохраняем личный аккаунт
        await db_conn.execute_query("""
            INSERT INTO auth.user_accounts(
                main_user_id, account_type, account_id)
            VALUES ($1, $2, $3)
            ON CONFLICT (main_user_id, account_type, account_id) DO NOTHING;
        """, params=(main_user_id, role, user_id),)

        # Сохраняем бизнес аккаунт если есть
        if business_id:
            await db_conn.execute_query("""
                INSERT INTO auth.user_accounts (
                    main_user_id, account_type, account_id)
                VALUES ($1, 'business', $2)
                ON CONFLICT (main_user_id, account_type, account_id) DO NOTHING;
            """, params=(main_user_id, business_id),)
            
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
                "business": business_id,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        await store_refresh_token(token_data)

        # Устанавливаем куки и редирект
        request.session.pop("error", None)
        response = RedirectResponse(url="/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response