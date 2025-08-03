import json
import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def business_register_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/business/register", response_class=HTMLResponse)
    async def get_register(request: Request, main_user_id: str = None):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("register-business.html", {
            "request": request, "error": error, "main_user_id": main_user_id
        })
    
    @auth_router.post("/business/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        business_phone: str = Form(...),
        niche: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        target_user_phone: str | None = Form(None),
        main_user_id: str | None = Form(None),
        current_user: dict | None = Depends(get_optional_entity)
    ):
        role = "business"
        mxr = username
        validator = AuthValidator("/business/register")

        # Валидация паролей
        resp = validator.validate_passwords_match(request, password, confirm_password)
        if resp: return resp
        resp = validator.validate_password(request, password)
        if resp: return resp

        # Определяем owner_phone и валидируем телефон 
        is_manager = bool(current_user.get("is_manager"))
        owner_phone = target_user_phone if is_manager and target_user_phone else business_phone
        resp = validator.validate_phone(request, owner_phone)
        if resp: return resp
        
        # Проверяем свободен ли ник
        if await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(mxr,)):
            request.session["error"] = "Такой ник уже занят"
            return RedirectResponse(url="/business/register", status_code=303)
        
        # Проверяем есть ли бизнес с таким номером телефона
        if await db_conn.execute_query("""
            SELECT business_id FROM role.businesses WHERE business_phone = $1;
        """, params=(business_phone,)):
            request.session["error"] = "Бизнес с таким номером уже существует"
            return RedirectResponse(url="/business/register", status_code=303)

        # # Определяем контекст создания
        # if is_manager:
        #     if target_user_phone:
        #         owner_phone = target_user_phone

        #         # Если пользователь уже есть - забираем его user_id
        #         rows = await db_conn.execute_query("""
        #             SELECT user_id FROM role.users WHERE user_phone = $1
        #         """, params=(owner_phone,))
        #         if rows:
        #             user_id = rows[0]["user_id"]
        # else:
        #     owner_phone = business_phone

        #     # Ищем user_id по своему телефону
        #     rows = await db_conn.execute_query("""
        #         SELECT user_id FROM role.users WHERE user_phone = $1
        #     """, params=(owner_phone,))
        #     if rows:
        #         user_id = rows[0]["user_id"]

        manager_data = {}
        if current_user and current_user.get("is_manager"):
            manager_data = {
                "manager_id": current_user.get("manager_id"),
                "manager_phone": current_user.get("manager_phone"),
            }
        manager_json = json.dumps(manager_data, default=str)
        # manager_id = current_user.get("manager_id") if is_manager else None

        # Здесь current_user["accounts"]["main_user"] — это ваш основной user_id
        if not main_user_id:
            main_user_id = current_user["accounts"].get("main_user") or current_user["accounts"].get("user")
        personal_user_id = current_user["accounts"].get("user") or main_user_id

        # Генерируем business_id и хэшируем пароль
        business_id = str(uuid.uuid4())
        hashed_password = pwd_context.hash(password)
        
        # Получаем пул соединений
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    # Вставляем данные пользователя
                    # await conn.execute("""
                    #     INSERT INTO role.businesses(
                    #         role, manager, mxr, user_id, business_owner_name, business_owner_phone, business_id, business_name, business_phone, business_password, business_niche)
                    #     VALUES($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    # """, role, manager_json, mxr, user_id, user_name, owner_phone, business_id, username, business_phone, hashed_password, niche)
                    
                    # Вставляем данные пользователя
                    await conn.execute("""
                        INSERT INTO role.businesses(
                            role, manager, mxr, business_id, business_name, business_phone, business_password, business_niche)
                        VALUES($1, $2, $3, $4, $5, $6, $7, $8)
                    """, role, manager_json, mxr, business_id, username, business_phone, hashed_password, niche)

                    # Фиксируем связь main_user → этот бизнес
                    await conn.execute("""
                        INSERT INTO auth.user_accounts(
                            main_user_id, account_type, account_id) 
                        VALUES ($1, 'business', $2)
                    """, main_user_id, business_id)

                    # # Если пользователь, то обновляем is_business
                    # if user_id:
                    #     await conn.execute("""
                    #         UPDATE role.users
                    #         SET is_business = TRUE, business_id = $1
                    #         WHERE user_id = $2;
                    #     """, business_id, user_id)

                    # Создаем страничку на mixlink
                    await conn.execute("""
                        INSERT INTO mxr.mixlink (role, mxr, user_id)
                        VALUES ($1, $2, $3)
                    """, role, mxr, business_id)
        except Exception as e:
            logging.error(f"Ошибка в транзакции регистрации: {e}")
            request.session["error"] = f"Ошибка при регистрации: {str(e)}"
            return RedirectResponse(url="/business/register", status_code=303)

        # Генерируем токены доступа
        jti = str(uuid.uuid4())
        token_data = {
            "phone": owner_phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": {
                "main_user": main_user_id,
                "user": personal_user_id,
                "business": business_id,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        await store_refresh_token(token_data)

        # Устанавливаем куки и редирект
        response = RedirectResponse(url="/business/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})
        
        return response