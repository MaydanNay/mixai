import os
import jwt
import uuid
import json
import logging
from jwt import PyJWTError
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Form, Request, HTTPException, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

    
def business_users(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.post("/business/users/add")
    async def add_business_user(
        request: Request,
        fullname: str = Form(...),
        role: str = Form(...),
        phone: str = Form(...),
        refresh_token: str = Cookie(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or current_user.get("active_role") != "business":
            raise HTTPException(status_code=403, detail="Нет доступа")

        business_id = current_user["business_id"]
        main_user = current_user["accounts"]["main_user"]

        # Нормализуем телефон (убрать пробелы)
        norm_phone = phone.strip()

        # Проверим — есть ли пользователь с таким телефоном
        existing = await db_conn.execute_query("""
            SELECT user_id 
            FROM role.users 
            WHERE user_phone = $1
        """, params=(norm_phone,))

        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    if existing:
                        user_id = existing[0]["user_id"]
                        # обновим запись пользователя — пометим как бизнес-пользователь, но не делаем владельцем
                        await conn.execute("""
                            UPDATE role.users
                                SET is_business = TRUE,
                                    business_id = $1
                            WHERE user_id = $2
                        """, business_id, user_id)
                    else:
                        user_id = str(uuid.uuid4())
                        await conn.execute("""
                            INSERT INTO role.users (
                                user_id, role, is_business, business_id, user_phone
                            ) VALUES ($1, 'user', TRUE, $2, $3)
                        """, user_id, business_id, norm_phone)

                    # Добавим/обновим запись в role.business_users (is_owner = FALSE)
                    await conn.execute("""
                        INSERT INTO role.business_users (
                            user_id, business_id, fullname, phone, is_owner
                        ) VALUES ($1, $2, $3, $4, FALSE)
                        ON CONFLICT (user_id, business_id) DO UPDATE
                            SET fullname = EXCLUDED.fullname, 
                                phone = EXCLUDED.phone, 
                                is_owner = FALSE
                    """, user_id, business_id, fullname, norm_phone)

                    # Опционально: можно связать с auth.user_accounts, если нужно разрешить переключение.
                    # Здесь пока НЕ добавляем запись в auth.user_accounts, чтобы не менять сессии.
        except Exception as e:
            logging.error(f"Ошибка при добавлении пользователя бизнеса: {e}")
            raise HTTPException(status_code=500, detail="Не удалось добавить пользователя")

        return RedirectResponse(url="/business/users", status_code=303)



    @business_router.get("/business/users", response_class=HTMLResponse)
    async def list_business_users(
        request: Request, 
        current_user: dict = Depends(get_current_entity)):
        if not current_user or current_user["active_role"] != "business":
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Получаем всех пользователей (владельцев и сотрудников)
        business_id = current_user.get("business_id")
        users = await db_conn.execute_query("""
            SELECT bu.user_id, bu.fullname, bu.phone, bu.is_owner, u.is_business, u.business_owner_name, u.business_owner_phone
            FROM role.business_users bu
                JOIN role.users u ON u.user_id = bu.user_id
            WHERE bu.business_id = $1
            ORDER BY 
                bu.is_owner DESC, bu.created_at
        """, params=(business_id,),)

        return templates.TemplateResponse("business-users.html", {
            "request": request, "business_users": users
        })


    @business_router.post("/business/users/add-owner")
    async def add_business_owner(
        request: Request,
        owner_name: str = Form(...),
        owner_phone: str = Form(...),
        refresh_token: str = Cookie(None),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or current_user["active_role"] != "business":
            raise HTTPException(status_code=403, detail="Нет доступа")

        # Отзываем текущий refresh-токен
        jti = None
        if refresh_token:
            try:
                payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                jti = None

        business_id = current_user["business_id"]
        main_user = current_user["accounts"]["main_user"]
        
        # Ищем существующего пользователя по телефону
        existing = await db_conn.execute_query("""
            SELECT user_id 
            FROM role.users 
            WHERE user_phone = $1
        """, params=(owner_phone,))

        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    
                    # Обновляем или создаем владельца бизнеса
                    if existing:
                        user_id = existing[0]["user_id"]
                        await conn.execute("""
                            UPDATE role.users
                                SET is_business = TRUE, 
                                    business_id = $1, 
                                    business_owner_phone = $2
                            WHERE user_id = $3
                        """, business_id, owner_phone, user_id)
                    else:
                        user_id = str(uuid.uuid4())
                        await conn.execute("""
                            INSERT INTO role.users (
                                user_id, role, is_business, business_id, business_owner_phone
                            ) VALUES ($1, 'user', TRUE, $2, $3)
                        """, user_id, business_id, owner_phone)

                    # Обновляем запись в role.businesses
                    await conn.execute("""
                        UPDATE role.businesses
                            SET user_id = $2, 
                                business_owner_name = $3, 
                                business_owner_phone = $4
                        WHERE business_id = $1
                    """, business_id, user_id, owner_name, owner_phone)

                    # Добавляем в role.business_users
                    await conn.execute("""
                        INSERT INTO role.business_users (
                            user_id, business_id, fullname, phone, is_owner
                        ) VALUES ($1, $2, $3, $4, TRUE)
                        ON CONFLICT (user_id, business_id) 
                        DO UPDATE
                            SET phone = EXCLUDED.phone, 
                                is_owner = TRUE
                    """, user_id, business_id, owner_name, owner_phone)

                    # Связываем в auth.user_accounts, чтобы можно было переключаться
                    await conn.execute("""
                        INSERT INTO auth.user_accounts (
                            main_user_id, account_type, account_id, session_jti
                        ) VALUES ($1, 'user', $2, $3)
                        ON CONFLICT (main_user_id, account_type, account_id, session_jti) 
                            DO NOTHING
                    """, main_user, user_id, jti)

        except Exception as e:
            logging.error(f"Ошибка при добавлении владельца бизнеса: {e}")
            raise HTTPException(status_code=500, detail="Не удалось добавить владельца")

        return RedirectResponse(url="/business/users", status_code=303)


    @business_router.post("/business/users/remove")
    async def remove_business_user(
        request: Request,
        user_id: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or current_user["active_role"] != "business":
            raise HTTPException(status_code=403, detail="Нет доступа")

        business_id = current_user["business_id"]
        main_user = current_user["accounts"]["main_user"]

        # Убедимся, что такой пользователь принадлежит этому бизнесу
        owner_check = await db_conn.execute_query("""
            SELECT is_owner 
            FROM role.business_users 
            WHERE business_id = $1 AND user_id = $2
        """, params=(business_id, user_id))
        if not owner_check:
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        # Отзываем все refresh-токены этого пользователя
        try:
            await db_conn.execute_query("""
                UPDATE auth.refresh_tokens 
                    SET revoked = TRUE 
                WHERE user_id = $1
            """, params=(user_id,), fetch=False)
        except Exception as e:
            logging.warning(f"Не удалось отозвать refresh токены для {user_id}: {e}")

        # Удаляем пользователя в одной транзакции
        pool = await db_conn.init_db_pool()
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():

                    # Удаляем из role.business_users
                    await conn.execute("""
                        DELETE FROM role.business_users 
                        WHERE business_id = $1 
                            AND user_id = $2
                    """, business_id, user_id)

                    # Сбрасываем флаг is_business в role.users
                    await conn.execute("""
                        UPDATE role.users
                            SET is_business = FALSE, 
                                business_id = NULL, 
                                business_owner_phone = NULL
                        WHERE user_id = $1
                    """, user_id)

                    # Удаляем связь в auth.user_accounts
                    await conn.execute("""
                        DELETE FROM auth.user_accounts
                        WHERE main_user_id = $1 
                            AND account_type = 'user' 
                            AND account_id = $2
                    """, main_user, user_id)

        except Exception as e:
            logging.error(f"Ошибка при удалении пользователя бизнеса: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить пользователя")

        return RedirectResponse(url="/business/users", status_code=303)
    




    @business_router.get("/business/users/{user_id}/json")
    async def get_business_user_json(
        user_id: str,
        current_user: dict = Depends(get_current_entity)
    ):
        # только для бизнес-ролей
        if not current_user or current_user["active_role"] != "business":
            raise HTTPException(status_code=403, detail="Нет доступа")

        business_id = current_user["business_id"]
        row = await db_conn.execute_query("""
            SELECT 
                bu.fullname       AS username,
                u.user_email      AS email,
                u.user_city       AS city,
                u.user_phone      AS phone,
                u.user_profile_avatar_image  AS avatar_url,
                u.user_profile_cover_image   AS cover_image
            FROM role.business_users bu
            JOIN role.users u ON u.user_id = bu.user_id
            WHERE bu.business_id = $1 AND bu.user_id = $2
            LIMIT 1
        """, params=(business_id, user_id))

        if not row:
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        user = row[0]
        return JSONResponse({
            "username":    user["username"],
            "email":       user["email"]    or "",
            "city":        user["city"]     or "",
            "phone":       user["phone"]    or "",
            "avatar_url":  user["avatar_url"] or "/common/images/default-avatar.svg",
            "cover_image": user["cover_image"] or ""
        })


    @business_router.post("/business/users/{user_id}/disable")
    async def disable_business_user(
        user_id: str,
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or current_user["active_role"] != "business":
            raise HTTPException(status_code=403, detail="Нет доступа")

        business_id = current_user["business_id"]

        # проверяем, что этот пользователь в нашей бизнес-группе
        exists = await db_conn.execute_query("""
            SELECT 1 FROM role.business_users 
            WHERE business_id = $1 
                AND user_id = $2
        """, params=(business_id, user_id))
        if not exists:
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        # отзываем все токены этого пользователя
        await db_conn.execute_query("""
            UPDATE auth.refresh_tokens 
                SET revoked = TRUE 
            WHERE user_id = $1
        """, params=(user_id,), fetch=False)

        # удаляем из бизнес-группы и сбрасываем флаг is_business
        async with (await db_conn.init_db_pool()).acquire() as conn:
            async with conn.transaction():
                await conn.execute("""
                    DELETE FROM role.business_users 
                    WHERE business_id = $1 
                        AND user_id = $2
                """, business_id, user_id)
                await conn.execute("""
                    UPDATE role.users
                    SET is_business = FALSE,
                        business_id = NULL,
                        business_owner_phone = NULL
                    WHERE user_id = $1
                """, user_id)

                # убираем у main_user связь для переключения
                main_user = current_user["accounts"]["main_user"]
                await conn.execute("""
                    DELETE FROM auth.user_accounts 
                    WHERE main_user_id = $1 
                        AND account_type = 'user' 
                        AND account_id = $2
                """, main_user, user_id)

        return JSONResponse({"detail": "ok"})
