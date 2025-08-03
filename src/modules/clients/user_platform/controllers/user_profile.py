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
    new_id: uuid.UUID,
):
    try:
        logging.info(f"\n\n\n▶️ Начало _switch_role: new_role={new_role}, new_id={new_id}\n\n\n")
        
        # Проверка авторизации
        if current_user is None or not current_user["accounts"].get(new_role):
            logging.warning(f"❌ Нет доступа к роли {new_role} у current_user.accounts={current_user.get('accounts')}")
            raise HTTPException(status_code=403, detail="Нет доступа к роли")
            
        # Отзываем старый refresh-токен
        try:
            data = jwt.decode(current_refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
            jti = data.get("jti")
            logging.info(f"🔄 Отзываем старый JTI={jti}")
            if jti:
                await revoke_refresh_token(jti)
        except Exception as e:
            logging.warning(f"⚠️ Ошибка при отзыве старого токена: {e}")
        except PyJWTError:
            pass

        # Формируем payload и URL редиректа
        if new_role == 'user':
            row = await db_conn.execute_query("""
                SELECT user_phone, mxr FROM role.users WHERE user_id = $1
            """, params=(new_id,))
            if not row:
                logging.error(f"❌ Пользователь {new_id} не найден в БД")
                raise HTTPException(status_code=404, detail="Пользователь не найден")
            
            phone = row[0].get('user_phone')
            mxr = row[0].get('mxr') or current_user.get("mxr")
            redirect_url = '/profile'
        else:
            biz_id = str(new_id)
            allowed = { str(b["business_id"]) for b in current_user.get("business_accounts", []) }
            if biz_id not in allowed:
                logging.warning(f"❌ Пользователь не имеет доступа к бизнес-аккаунту {biz_id}, доступные: {allowed}")
                raise HTTPException(status_code=403, detail="Нет доступа к этому бизнес-аккаунту")
            
            row = await db_conn.execute_query("""
                SELECT business_phone, mxr FROM role.businesses WHERE business_id = $1
            """, params=(biz_id,))
            if not row:
                logging.error(f"❌ Бизнес {biz_id} не найден в БД")
                raise HTTPException(status_code=404, detail="Бизнес-аккаунт не найден")
            
            phone = row[0].get("business_phone")
            mxr = row[0].get("mxr") or current_user.get('mxr')
            redirect_url = '/business/profile'

        logging.info(f"\n\n\nℹ️ Считали из БД: phone={phone}, mxr={mxr}, redirect_url={redirect_url}\n\n\n")

        # Скопировать старый словарь и обновить нужный ключ
        new_accounts = dict(current_user["accounts"])
        new_accounts[new_role] = str(new_id) 

        # Генерим и сохраняем новые токены
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": str(uuid.uuid4()),
            "active_role": new_role,
            "accounts": new_accounts,
        }
        logging.info(f"🔄 Новый payload для токенов: {token_data}")
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        await store_refresh_token(token_data)
        logging.info("\n\n\n✅ Сгенерированы и сохранены новые токены\n\n\n")

        # Возвращаем редирект с куками
        response = RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": new_role})

        logging.info(f"🔀 Успешно переключились на {new_role}, редиректим на {redirect_url}")
        return response
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"💥 Неожиданная ошибка в _switch_role: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера")

def user_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile", response_class=HTMLResponse)
    async def get_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        is_owner = bool(current_user.get("mxr"))
        is_admin = current_user.get("is_admin")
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
    async def logout(
        response: Response,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            return RedirectResponse(url="/login", status_code=302)
        
        # Отзываем текущий refresh-токен
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass
        
        # Определяем, из какой роли сейчас выходим
        main_user = current_user["accounts"]["main_user"]
        user_id = current_user.get("user_id")
        if user_id:
            try:
                await db_conn.execute_query("""
                    DELETE FROM auth.user_accounts
                    WHERE main_user_id = $1 AND account_type = 'user' AND account_id = $2
                """, params=(main_user, user_id),)
            except Exception as e:
                logging.error(f"Ошибка удаления связи личного аккаунта {user_id}: {e}")

        # Смотрим, какие аккаунты ещё остались, и переключаемся на первый
        remaining = await db_conn.execute_query("""
            SELECT account_type, account_id
            FROM auth.user_accounts
            WHERE main_user_id = $1
            ORDER BY 
                CASE WHEN account_type = 'user' THEN 0 ELSE 1 END, account_id
        """, params=(main_user,),)

        # Если есть куда «переключиться», используем общий _switch_role
        if remaining:
            next_role = remaining[0]["account_type"]
            next_id = remaining[0]["account_id"]
            return await _switch_role(
                current_user,
                current_refresh_token,
                next_role,
                next_id,
            )
        
        redirect_response = RedirectResponse(url="/login", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")

        return redirect_response

    @user_router.post("/delete")
    async def delete_user_account(
        request: Request, 
        current_user: dict = Depends(get_current_entity), 
        current_refresh_token: str = Cookie(None)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)

        # Провека ID личного аккаунта
        main_user = current_user["accounts"]["main_user"]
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

        # Проверяем, что у main_user ещё есть аккаунты
        remaining = await db_conn.execute_query("""
            SELECT account_type, account_id
            FROM auth.user_accounts
            WHERE main_user_id = $1 AND NOT (account_type = 'user' AND account_id = $2)
            ORDER BY 
                CASE WHEN account_type = 'user' THEN 0 ELSE 1 END, account_id
        """, params=(main_user, user_id,))
                
        # Удаляем пользователя из БД
        try:
            async with (await db_conn.init_db_pool()).acquire() as conn:
                async with conn.transaction():
                    # # Сначала найдём все бизнесы, где он был owner
                    # biz_rows = await conn.fetch("""
                    #     SELECT business_id FROM role.businesses WHERE user_id = $1
                    # """, user_id)
                    # biz_ids = [r["business_id"] for r in biz_rows]

                    # # «Отключаем» связь у users
                    # await conn.execute("""
                    #     UPDATE role.users
                    #     SET is_business = FALSE, business_id = NULL
                    #     WHERE user_id = $1
                    # """, user_id)

                    # Удаляем mixlink
                    await conn.execute("""
                        DELETE FROM mxr.mixlink WHERE user_id = $1
                    """, user_id,)

                    # Удаляем связь в user_accounts
                    await conn.execute("""
                        DELETE FROM auth.user_accounts
                        WHERE main_user_id = $1 AND account_type = 'user' AND account_id = $2;
                    """, main_user, user_id,)

                    # Отзываем все токены
                    await conn.execute("""
                        UPDATE auth.refresh_tokens
                        SET revoked = TRUE
                        WHERE user_id = $1
                    """, user_id,)

                    # Удаляем личный аккаунт
                    await conn.execute("""
                        DELETE FROM role.users WHERE user_id = $1
                    """, user_id,)
        except Exception as e:
            logging.error(f"Ошибка при удалении пользователя {user_id}: {e}")
            raise HTTPException(status_code=500, detail="Не удалось удалить аккаунт")

        if remaining:
            next_role = remaining[0]["account_type"]
            next_id = remaining[0]["account_id"]
            return await _switch_role(
                current_user,
                current_refresh_token,
                next_role if next_role == "business" else "user",
                next_id,
            )
        
        response = RedirectResponse(url="/login", status_code=302)
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

        return response



    @user_router.post("/profile/switch-user")
    async def switch_to_user(
        payload: SwitchPayload,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        return await _switch_role(current_user, current_refresh_token, "user", payload.id)

    @user_router.post("/profile/switch-business")
    async def switch_to_business(
        payload: SwitchPayload,
        current_user: dict = Depends(get_current_entity),
        current_refresh_token: str = Cookie(None)
    ):
        return await _switch_role(current_user, current_refresh_token, "business", payload.id)