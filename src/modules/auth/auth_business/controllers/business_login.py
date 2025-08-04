import uuid
import json
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Form, Request, Depends
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, revoke_refresh_token, store_refresh_token

logger = logging.getLogger(__name__)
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
        current_user: dict | None = Depends(get_optional_entity)
    ):
        role = "business"
        business_phone = form_data.business_phone
        business_password = form_data.password

        # Валидация паролей и номера телефона
        validator = AuthValidator("/login")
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
            request.session["error"] = "Ошибка извлечения идентификатора бизнеса"
            return RedirectResponse(url="/business/login", status_code=303)

        # Отзываем все старые refresh-токены этого пользователя
        old_rows = await db_conn.execute_query("""
            SELECT jti FROM auth.refresh_tokens WHERE user_id = $1 AND revoked = FALSE;
        """, params=(business_id,),)
        for row in old_rows:
            await revoke_refresh_token(row["jti"])

        # Парсим JSONB manager-данные
        raw_mgr = biz.get("manager") or {}
        if isinstance(raw_mgr, str):
            try:
                mgr = json.loads(raw_mgr)
            except json.JSONDecodeError:
                mgr = {}
        else:
            mgr = raw_mgr
        manager_id = mgr.get("manager_id")

        # # Достаём связанный личный аккаунт
        # user_rows = await db_conn.execute_query("""
        #     SELECT user_id, business_id FROM role.users WHERE user_phone = $1;
        # """, params=(business_phone,))
        # if user_rows:
        #     user_from_rows = user_rows[0]["user_id"]

        # Устанавливаем главный user_id
        if current_user:
            main_user_id = main_user_id or current_user["accounts"]["main_user"]
            # user_id = current_user["accounts"].get("user")
        else:
            main_user_id = main_user_id or business_id
            # user_id = user_from_rows
            user_id = None

        # Сохраняем бизнес аккаунт
        await db_conn.execute_query("""
            INSERT INTO auth.user_accounts (
                main_user_id, account_type, account_id)
            VALUES ($1, $2, $3)
            ON CONFLICT (main_user_id, account_type, account_id) DO NOTHING;
        """, params=(main_user_id, role, business_id),)

        # # Сохраняем личный аккаунт если есть
        # if user_id:
            # await db_conn.execute_query("""
            #     INSERT INTO auth.user_accounts(
            #         main_user_id, account_type, account_id)
            #     VALUES ($1, 'user', $2)
            #     ON CONFLICT (main_user_id, account_type, account_id) DO NOTHING;
            # """, params=(main_user_id, role, user_id),)

        # Генерируем токены доступа
        jti = str(uuid.uuid4())
        token_data = {
            "phone": business_phone,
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
        response = RedirectResponse(url="/business/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response