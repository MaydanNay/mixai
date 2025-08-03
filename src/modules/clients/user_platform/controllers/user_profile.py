import os
import jwt
import uuid
import logging
from jwt import PyJWTError
from pydantic import BaseModel
from passlib.context import CryptContext
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Form, Request, Response, HTTPException, status

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.auth_mixai.utils.token_security import (
    revoke_refresh_token,
    create_access_token,
    create_refresh_token,
    store_refresh_token
)
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SwitchPayload(BaseModel):
    id: uuid.UUID

async def _switch_role(
    current_user: dict,
    current_refresh_token: str,
    new_role: str,
):
    # Проверка авторизации
    if current_user is None or not current_user["accounts"].get(new_role):
        raise HTTPException(status_code=403, detail="Нет доступа к роли")

    # Отзываем старый refresh-токен
    try:
        data = jwt.decode(current_refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
        jti = data.get("jti")
        if jti:
            await revoke_refresh_token(jti)
    except PyJWTError:
        pass

    # Формируем payload и URL редиректа
    if new_role == 'user':
        phone = current_user.get('user_phone') or current_user.get('business_phone')
        mxr = current_user.get('mxr')
        redirect_url = '/profile'
    else:
        biz_id = current_user["accounts"].get("business")
        if not biz_id:
            raise HTTPException(status_code=403, detail="Нет доступа к бизнес-аккаунту")
        
        row = await db_conn.execute_query("""
            SELECT business_phone, mxr FROM role.businesses WHERE business_id = $1
        """, (biz_id,))
        if not row:
            raise HTTPException(status_code=404, detail="Бизнес-аккаунт не найден")
        
        phone = row[0]["business_phone"]
        mxr = row[0].get("mxr") or current_user.get('mxr')
        redirect_url = '/business/profile'

    # Генерим и сохраняем новые токены
    token_data = {
        "phone": phone,
        "mxr": mxr,
        "jti": str(uuid.uuid4()),
        "active_role": new_role,
        "accounts": current_user["accounts"],
    }
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    await store_refresh_token(token_data)

    # Возвращаем редирект с куками
    response = RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)
    await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": new_role})

    return response


def user_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile", response_class=HTMLResponse)
    async def get_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        # Показываем, что это именно личный профиль
        is_owner = bool(current_user.get("mxr"))
        is_admin = current_user.get("is_admin")

        # Просто достаём готовые списки из unified_verification
        main_user_id = current_user["accounts"]["main_user"]
        personal_accounts = current_user.get("personal_accounts", [])
        business_accounts = current_user.get("business_accounts", [])

        manager_fullname = current_user.get("manager_fullname") or "Укажите ваше ФИО"
        manager_whatsapp = current_user.get("manager_whatsapp") or "Укажите ваш whatsapp"
        manager_telegram = current_user.get("manager_telegram") or "Укажите ваш telegram"
        manager_phone = current_user.get("manager_phone") or current_user.get("user_phone")

        return templates.TemplateResponse("user-profile.html", {
            "request": request,
            "username": current_user.get("user_name") or "Укажите имя",
            "mxr": current_user.get("mxr") or "mxr.kz/",
            "phone": current_user.get("user_phone") or "Укажите номер телефона",
            "email": current_user.get("user_email") or "Укажите почту",
            "city": current_user.get("user_city") or "Укажите город",
            "cover_image": current_user.get("user_profile_cover_image") or "",
            "avatar_image": current_user.get("user_profile_avatar_image") or "/common/images/default-avatar.svg",

            "is_owner": is_owner,
            "is_admin": is_admin,
            "is_manager": current_user.get("is_manager"),
            "is_business": current_user.get("is_business"),

            "main_user_id": main_user_id,
            "personal_accounts": personal_accounts,
            "business_accounts": business_accounts,
            
            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone
        })


    @user_router.get("/logout")
    async def logout(response: Response, current_refresh_token: str = Cookie(None)):
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass
            
        redirect_response = RedirectResponse(url="/login", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")

        return redirect_response

    @user_router.post("/delete")
    async def delete_user_account(
        request: Request, current_user: dict = Depends(get_current_entity), current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

        # Провека ID личного аккаунта
        user_id = current_user.get("user_id")
        if not user_id:
            raise HTTPException(status_code=400, detail="Нет данных для удаления аккаунта")

        # Отзовём текущий refresh_token
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass

        # # Удаляем пользователя из БД
        # try:
        #     await db_conn.execute_query("""
        #         DELETE FROM role.users WHERE user_id = $1;
        #     """, params=(user_id,), fetch=False)

        #     # Удаляем аккаунт mixlink
        #     await db_conn.execute_query("""
        #         DELETE FROM mxr.mixlink WHERE user_id = $1;
        #     """, params=(user_id,), fetch=False)
        # except Exception as e:
        #     logging.error(f"Ошибка при удалении пользователя {user_id}: {e}")
        #     raise HTTPException(status_code=500, detail="Не удалось удалить аккаунт")

        try:
            async with (await db_conn.init_db_pool()).acquire() as conn:
                async with conn.transaction():
                    # Сначала найдём все бизнесы, где он был owner
                    biz_rows = await conn.fetch("""
                        SELECT business_id FROM role.businesses WHERE user_id = $1
                    """, user_id)
                    biz_ids = [r["business_id"] for r in biz_rows]

                    # «Отключаем» связь у users
                    await conn.execute("""
                        UPDATE role.users
                        SET is_business = FALSE, business_id = NULL
                        WHERE user_id = $1
                    """, user_id)

                    # Удаляем сами бизнес-аккаунты
                    if biz_ids:
                        await conn.execute("""
                            DELETE FROM role.businesses WHERE user_id = $1
                        """, user_id)

                    # Удаляем mixlink для пользователя и бизнес-аккаунта
                    await conn.execute("""
                        DELETE FROM mxr.mixlink WHERE user_id = $1
                    """, user_id)
                    for bid in biz_ids:
                        await conn.execute("""
                            DELETE FROM mxr.mixlink WHERE user_id = $1
                        """, bid)

                    # Отзываем все refresh-токены пользователя и бизнесов
                    await conn.execute("""
                        UPDATE auth.refresh_tokens
                        SET revoked = TRUE
                        WHERE user_id = $1 OR user_id = ANY($2::uuid[])
                    """, user_id, biz_ids)
        except Exception as e:
            logging.error(f"Ошибка при удалении пользователя {user_id}: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить аккаунт")

        # Чистим куки и редиректим на главную или на страницу регистрации
        response = RedirectResponse(url="/", status_code=302)
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

        return response



    @user_router.post("/profile/switch-user")
    async def switch_to_user(
        payload: SwitchPayload,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        return await _switch_role(current_user, current_refresh_token, "user")

    @user_router.post("/profile/switch-business")
    async def switch_to_business(
        payload: SwitchPayload,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        return await _switch_role(current_user, current_refresh_token, "business")
    















































    @user_router.post("/profile/add-user")
    async def add_personal_account(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        current_user: dict = Depends(get_current_entity),
    ):
        if not current_user:
            raise HTTPException(401, "Нужно быть залогиненным")

        validator = AuthValidator("/profile")
        resp = validator.validate_passwords_match(request, password, confirm_password)
        if resp: return resp
        resp = validator.validate_password(request, password)
        if resp: return resp
        
        main_user_id = current_user["accounts"]["main_user"]

        # Проверить, не занят ли телефон/ник
        exists = await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink WHERE mxr = $1
        """, params=(username,))
        if exists:
            request.session["error"] = "Ник занят"
            return RedirectResponse("/profile", status_code=303)

        exists_phone = await db_conn.execute_query("""
            SELECT 1 FROM role.users WHERE user_phone = $1
        """, params=(phone,))
        if exists_phone:
            request.session["error"] = "Этот номер уже используется"
            return RedirectResponse("/profile", status_code=303)


        # Создать user_id и запихнуть в БД
        new_user_id = str(uuid.uuid4())
        hashed = pwd_context.hash(password)
        async with (await db_conn.init_db_pool()).acquire() as conn:
            async with conn.transaction():
                await conn.execute("""
                    INSERT INTO role.users(role, mxr, user_id, user_name, user_phone, user_password) 
                    VALUES($1, $2, $3, $4, $5, $6)
                """, "user", username, new_user_id, username, phone, hashed)
                
                await conn.execute("""
                    INSERT INTO auth.user_accounts(main_user_id, account_type, account_id) 
                    VALUES($1, 'user', $2)
                """, main_user_id, new_user_id)

                await conn.execute("""
                    INSERT INTO mxr.mixlink(role, mxr, user_id) 
                    VALUES($1, $2, $3)
                """, "user", username, new_user_id)

        return RedirectResponse("/profile", status_code=303)
    

    @user_router.post("/profile/add-business")
    async def add_business_account(
        request: Request,
        business_name: str = Form(...),
        phone: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        current_user: dict = Depends(get_current_entity),
    ):
        if not current_user:
            raise HTTPException(401, "Нужно быть залогиненным")

        validator = AuthValidator("/business/profile")
        resp = validator.validate_passwords_match(request, password, confirm_password)
        if resp: return resp
        resp = validator.validate_password(request, password)
        if resp: return resp
        
        main_user_id = current_user["accounts"]["main_user"]

        exists = await db_conn.execute_query("SELECT 1 FROM mxr.mixlink WHERE mxr = $1", (business_name,))
        if exists:
            request.session["error"] = "Ник занят"
            return RedirectResponse("/profile", status_code=303)

        exists_phone = await db_conn.execute_query("SELECT 1 FROM role.businesses WHERE business_phone = $1", (phone,))
        if exists_phone:
            request.session["error"] = "Этот номер уже используется"
            return RedirectResponse("/profile", status_code=303)


        # Проверки аналогично add-personal-account...
        new_biz_id = str(uuid.uuid4())
        hashed = pwd_context.hash(password)
        async with (await db_conn.init_db_pool()).acquire() as conn:
            async with conn.transaction():
                await conn.execute("""
                    INSERT INTO role.businesses (
                        role, mxr, business_id, business_name, business_phone, business_password) 
                    VALUES($1, $2, $3, $4, $5, $6)
                """, "business", business_name, new_biz_id, business_name, phone, hashed)
                
                await conn.execute("""
                    INSERT INTO auth.user_accounts(main_user_id, account_type, account_id) 
                    VALUES($1, 'business', $2)
                """, main_user_id, new_biz_id)

                await conn.execute("""
                    INSERT INTO mxr.mixlink(role, mxr, user_id) 
                    VALUES($1, $2, $3)
                """, "business", business_name, new_biz_id)

        return RedirectResponse("/profile", status_code=303)
