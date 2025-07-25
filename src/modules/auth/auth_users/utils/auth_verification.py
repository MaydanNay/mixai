import os
import jwt
import json
import logging
from uuid import uuid4
from typing import Optional, Dict
from fastapi import Cookie, Response
from jwt import PyJWTError, ExpiredSignatureError

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import verify_refresh_token_db, revoke_refresh_token, create_access_token, create_refresh_token, store_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

async def get_current_user(
    response: Response, access_token: str = Cookie(None), refresh_token: str = Cookie(None)
) -> Optional[Dict]:
    """Проверяем токен доступа и извлекаем информацию о пользователе"""
    payload = None

    if access_token:
        try:
            payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        except ExpiredSignatureError:
            if not refresh_token:
                return None

            old = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
            old_jti = old.get("jti")
            phone = old.get("phone")
            role = old.get("role")
            mxr = old.get("mxr")
            user_id = old.get("user_id")
            if None in (old_jti, phone, role, mxr, user_id):
                return None
    
            # Проверяем в БД
            token_record = await verify_refresh_token_db(old_jti)
            if not token_record:
                return None
            
            # Отзываем старый и создаём новый batch
            await revoke_refresh_token(old_jti)
            new_jti = str(uuid4())
            data = {"jti": new_jti, "phone": phone, "role": role, "mxr": mxr, "user_id": user_id}
            new_access = create_access_token(data)
            new_refresh = create_refresh_token(data)
            await store_refresh_token(data)

            # Ставим куки
            await set_cookies(response, {"access_token":  new_access, "refresh_token": new_refresh})

            # Берём payload уже из нового токена
            payload = jwt.decode(new_access, SECRET_KEY, algorithms=[ALGORITHM])
        except PyJWTError:
            return None
    else:
        return None

    phone = payload.get("phone")
    role = payload.get("role")
    mxr = payload.get("mxr")
    user_id = payload.get("user_id")
    if None in (phone, role, mxr, user_id):
        return None

    # Выполнение запроса к БД
    try:
        rows = await db_conn.execute_query("""
            SELECT * FROM managers_and_businesses.users WHERE user_phone = $1;
        """, params=(phone,))
    except Exception as e:
        logging.error(f"Ошибка при получении данных пользователя с phone {phone}: {e}")
        return None 
    if not rows or str(rows[0].get(f"user_id")) != user_id:
        return None
    
    # Проверка соответствия токена в БД
    user = dict(rows[0])
    user["role"] = role
    logging.info(f"[ПРОВЕРКА] user: {json.dumps(user, indent=4, ensure_ascii=False, default=str)}")

    return user