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
from src.modules.clients.user_platform.controllers.user_profile import _switch_role
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

def business_profile(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/profile", response_class=HTMLResponse)
    async def get_business_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        is_owner = bool(current_user.get("mxr"))
        if_manager = bool(current_user.get("manager"))
        main_user_id = current_user["accounts"]["main_user"]
        personal_accounts = current_user.get("personal_accounts", [])
        business_accounts = current_user.get("business_accounts", [])

        return templates.TemplateResponse("business-profile.html", {
            "request": request,
            "username": current_user.get("business_name") or "Укажите название бизнеса",
            "mxr": current_user.get("mxr") or "mxr.kz/",
            "fullname": current_user.get("business_owner_name") or "Не назначен",
            "phone": current_user.get("business_phone") or "Укажите номер телефона",
            "email": current_user.get("business_email") or "Укажите почту",
            "city": current_user.get("business_city") or "Укажите город",
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or "/common/images/default-avatar.svg",
            
            "is_owner": is_owner,
            "if_manager": if_manager,
            
            "main_user_id": main_user_id,
            "personal_accounts": personal_accounts,
            "business_accounts": business_accounts,

            "business_owner_phone": current_user.get("business_owner_phone") or "",
            "has_business_owner": bool(current_user.get("business_owner_phone")),
        })

    @business_router.get("/business/profile-data")
    async def get_business_profile_data(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return {
            "username": current_user.get("business_name") or "",
            "mxr": current_user.get("mxr") or "",
            "fullname": current_user.get("business_owner_name") or "",
            "phone": current_user.get("business_phone") or "",
            "email": current_user.get("business_email") or "",
            "city": current_user.get("business_city") or "",
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or ""
        }
    
    @business_router.get("/business/logout")
    async def business_logout(
        request: Request,
        current_user: dict = Depends(get_current_entity),
        refresh_token: str = Cookie(None)
    ):
        if current_user is None or current_user["active_role"] != "business":
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)
        
        # Получаем JTI из refresh_token
        try:
            payload = jwt.decode(refresh_token or "", os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM")])
            jti = payload.get("jti")
        except Exception:
            jti = None

        # Если есть JTI - отзываем его сразу
        if not jti:
            await revoke_refresh_token(jti)
        else:
            redirect_response = RedirectResponse(url="/business/login", status_code=302)
            redirect_response.delete_cookie("access_token")
            redirect_response.delete_cookie("refresh_token")
            redirect_response.delete_cookie("role")

            return redirect_response
        
        business_id = current_user["accounts"]["business"]

        # Если переключаться некуда - удаляем свою запись и отзыв токена
        pool = await db_conn.init_db_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():

                # Отзываем старый токен
                await revoke_refresh_token(jti)

                # Удаляем этот аккаунт из сессии
                await conn.execute("""
                    DELETE FROM auth.user_accounts
                    WHERE account_id = $1 AND session_jti = $2
                """, business_id, jti)

                # Проверяем, остался ли ещё кто-то в этой сессии
                rows = await conn.fetch("""
                    SELECT account_type, account_id
                    FROM auth.user_accounts
                    WHERE session_jti = $1
                    ORDER BY created_at ASC
                    LIMIT 1
                """, jti)

        
        # Если никого не осталось — полный logout
        if not rows:
            redirect_response = RedirectResponse(url="/login", status_code=302)
            redirect_response.delete_cookie("access_token")
            redirect_response.delete_cookie("refresh_token")
            redirect_response.delete_cookie("role")

            return redirect_response
        
        #  Подчищаем current_user
        next_role = rows[0]["account_type"]
        next_id = rows[0]["account_id"]

        # обновляем в памяти только на следующий бизнес
        current_user["business_accounts"] = [
            a for a in current_user["business_accounts"]
            if str(a["business_id"]) != str(business_id)
        ]
        current_user["accounts"]["business"] = str(next_id)

        return await _switch_role(current_user, refresh_token, next_role, next_id)


    @business_router.post("/business/delete")
    async def delete_business_account(
        request: Request, 
        response: Response,
        current_user: dict = Depends(get_current_entity), 
        refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=302)

        # Провека бизнес‑аккаунта
        main_user = current_user["accounts"]["main_user"]
        business_id = current_user["accounts"]["business"]

        # Отзываем текущий refresh_token
        try:
            payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
            old_jti = payload.get("jti")
            if old_jti:
                await revoke_refresh_token(old_jti)
                await db_conn.execute_query("""
                    DELETE FROM auth.user_accounts 
                    WHERE account_id = $1 AND session_jti = $2
                """, params=(business_id, old_jti))
        except PyJWTError:
            old_jti = None

        # Собираем список оставшихся аккаунтов исключая текущий
        remaining = await db_conn.execute_query("""
            SELECT account_type, account_id
            FROM auth.user_accounts
            WHERE main_user_id = $1 AND NOT (account_type = 'business' AND account_id = $2)
            ORDER BY created_at ASC
        """, params=(main_user, business_id),)

        try:
            pool = await db_conn.init_db_pool()
            async with pool.acquire() as conn:
                async with conn.transaction():

                    # Удаляем аккаунт mixlink
                    await conn.execute("""
                        DELETE FROM mxr.mixlink WHERE user_id = $1;
                    """, business_id,)

                    # Удаляем связь в user_accounts
                    await conn.execute("""
                        DELETE FROM auth.user_accounts
                        WHERE main_user_id = $1 AND account_type = 'business' AND account_id = $2
                    """, main_user, business_id,)

                    # Отзываем refresh_tokens
                    await conn.execute("""
                        UPDATE auth.refresh_tokens
                        SET revoked = TRUE
                        WHERE user_id = $1
                    """, business_id,)

                    # Удаляем бизнес аккаунт
                    await conn.execute("""
                        DELETE FROM role.businesses WHERE business_id = $1;
                    """, business_id,)

                    # Сбрасываем флаг у пользователя
                    await conn.execute("""
                        UPDATE role.users
                        SET is_business = FALSE, business_id = NULL, business_owner_name = NULL, business_owner_phone = NULL
                        WHERE business_id = $1;
                    """, business_id,)

        except Exception as e:
            logging.error(f"Ошибка при удалении бизнес‑аккаунта {business_id}: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить бизнес‑аккаунт")

        # Если остались аккаунты - переключаемся
        if remaining:
            next_role = remaining[0]["account_type"]
            next_id = remaining[0]["account_id"]
            return await _switch_role(current_user, refresh_token, next_role, next_id)
        
        # Иначе - очищаем куки и редиректим на авторизацию
        response = RedirectResponse(url="/business/login", status_code=302)
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")
        response.delete_cookie("role")

        return response
    





    @business_router.get("/business/feedback", response_class=HTMLResponse)
    async def list_business_users(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or current_user["active_role"] != "business":
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Парсим manager
        raw_manager = current_user.get("manager")
        if isinstance(raw_manager, str):
            try:
                manager = json.loads(raw_manager)
            except json.JSONDecodeError:
                logging.error(f"Не удалось распарсить manager JSON: {raw_manager}")
                manager = {}
        else:
            manager = raw_manager or {}
            
        if_manager = bool(manager)
        manager_fullname = manager.get("manager_fullname") or ""
        manager_whatsapp = manager.get("manager_whatsapp") or ""
        manager_telegram = manager.get("manager_telegram") or ""
        manager_phone = manager.get("manager_phone") or ""
        
        return templates.TemplateResponse("business-feedback.html", {
            "request": request, 
            "if_manager": if_manager,
            "manager_fullname": manager_fullname,
            "manager_whatsapp": manager_whatsapp,
            "manager_telegram": manager_telegram,
            "manager_phone": manager_phone
        })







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
            SELECT user_id FROM role.users WHERE user_phone = $1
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
                            SET is_business = TRUE, business_id = $1, business_owner_phone = $2
                            WHERE user_id = $3
                        """, business_id, owner_phone, user_id)
                    else:
                        user_id = str(uuid.uuid4())
                        await conn.execute("""
                            INSERT INTO role.users (
                                user_id, role, is_business, business_id, business_owner_phone)
                            VALUES ($1, 'user', TRUE, $2, $3)
                        """, user_id, business_id, owner_phone)

                    # Обновляем запись в role.businesses
                    await conn.execute("""
                        UPDATE role.businesses
                        SET user_id = $2, business_owner_name = $3, business_owner_phone = $4
                        WHERE business_id = $1
                    """, business_id, user_id, owner_name, owner_phone)

                    # Добавляем в role.business_users
                    await conn.execute("""
                        INSERT INTO role.business_users (
                            user_id, business_id, fullname, phone, is_owner)
                        VALUES ($1, $2, $3, $4, TRUE)
                        ON CONFLICT (user_id, business_id) DO UPDATE
                            SET phone = EXCLUDED.phone, is_owner = TRUE
                    """, user_id, business_id, owner_name, owner_phone)

                    # Связываем в auth.user_accounts, чтобы можно было переключаться
                    await conn.execute("""
                        INSERT INTO auth.user_accounts (
                            main_user_id, account_type, account_id, session_jti)
                        VALUES ($1, 'user', $2, $3)
                        ON CONFLICT (main_user_id, account_type, account_id, session_jti) DO NOTHING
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
            SELECT is_owner FROM role.business_users WHERE business_id = $1 AND user_id = $2
        """, params=(business_id, user_id))
        if not owner_check:
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        # Отзываем все refresh-токены этого пользователя
        try:
            await db_conn.execute_query("""
                UPDATE auth.refresh_tokens SET revoked = TRUE WHERE user_id = $1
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
                        DELETE FROM role.business_users WHERE business_id = $1 AND user_id = $2
                    """, business_id, user_id)

                    # Сбрасываем флаг is_business в role.users
                    await conn.execute("""
                        UPDATE role.users
                        SET is_business = FALSE, business_id = NULL, business_owner_phone = NULL
                        WHERE user_id = $1
                    """, user_id)

                    # Удаляем связь в auth.user_accounts
                    await conn.execute("""
                        DELETE FROM auth.user_accounts
                        WHERE main_user_id = $1 AND account_type = 'user' AND account_id = $2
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
            WHERE business_id = $1 AND user_id = $2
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
                    WHERE business_id = $1 AND user_id = $2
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
