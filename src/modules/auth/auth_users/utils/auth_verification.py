import os
import jwt
import json
import logging
from uuid import uuid4
from typing import Optional, Dict
from fastapi import Cookie, HTTPException, Response, status
from jwt import PyJWTError, ExpiredSignatureError

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import verify_refresh_token_db, revoke_refresh_token, create_access_token, create_refresh_token, store_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

# Функция-утилита для «рефреша» (декод refresh -> выдача новых токенов)
async def do_refresh(response, refresh_token):
    try:
        old = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:
        # Refresh тоже просрочен — сбросим куки и 401
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired"
        )

    # Берём необходимые поля
    old_jti = old.get("jti")
    phone, role, mxr, user_id = (
        old.get("phone"),
        old.get("role"),
        old.get("mxr"),
        old.get("user_id"),
    )
    if None in (old_jti, phone, role, mxr, user_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    # Проверяем, что JTI есть в БД
    if not await verify_refresh_token_db(old_jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    # Отзываем старый и создаём новый сет токенов
    await revoke_refresh_token(old_jti)
    new_jti = str(uuid4())
    data = {
        "jti": new_jti,
        "phone": phone,
        "role": role,
        "mxr": mxr,
        "user_id": user_id,
    }
    new_access = create_access_token(data)
    new_refresh = create_refresh_token(data)
    await store_refresh_token(data)

    # Ставим куки
    await set_cookies(response, {
        "access_token": new_access,
        "refresh_token": new_refresh
    })

    # Возвращаем payload из нового access
    return jwt.decode(new_access, SECRET_KEY, algorithms=[ALGORITHM])


async def get_current_user(
    response: Response, access_token: str = Cookie(None), refresh_token: str = Cookie(None)
) -> Optional[Dict]:
    """Проверяем токен доступа, при необходимости обновляем через refresh и возвращаем пользователя."""
    if not access_token and not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    
    try:
        if access_token:
            payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        else:
            payload = await do_refresh(response, refresh_token)
    except ExpiredSignatureError:
        payload = await do_refresh(response, refresh_token)
    except PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    
    # Проверяем содержимое payload
    phone = payload.get("phone")
    role = payload.get("role")
    mxr = payload.get("mxr")
    user_id = payload.get("user_id")
    if None in (phone, role, mxr, user_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    # Выполнение запроса к БД
    try:
        rows = await db_conn.execute_query("""
            SELECT * FROM role.users WHERE user_phone = $1;
        """, params=(phone,))
    except Exception as e:
        logging.error(f"Ошибка при получении данных пользователя с phone {phone}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    if not rows or str(rows[0].get(f"user_id")) != user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    
    # Проверка соответствия токена в БД
    user = dict(rows[0])
    user["role"] = role
    logging.info(f"[ПРОВЕРКА] user: {json.dumps(user, indent=4, ensure_ascii=False, default=str)}")

    return user


from typing import Optional
from fastapi import Cookie, Response

async def get_optional_user(
    response: Response,
    access_token: str = Cookie(None),
    refresh_token: str = Cookie(None)
) -> Optional[Dict]:
    """Пытаемся вытащить current_user, но в случае ошибки — возвращаем None вместо 401."""
    try:
        return await get_current_user(response, access_token, refresh_token)
    except HTTPException:
        return None
