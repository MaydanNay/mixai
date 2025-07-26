import os
import json
import logging
from uuid import UUID, uuid4
from typing import Optional, Dict
from fastapi import Cookie, Response
from datetime import datetime, timedelta, timezone
import jwt
from jwt import PyJWTError, ExpiredSignatureError

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS"))
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))
if not ACCESS_TOKEN_EXPIRE_MINUTES:
    logging.info(f"ACCESS_TOKEN_EXPIRE_MINUTES нет доступа {ACCESS_TOKEN_EXPIRE_MINUTES}")

def serialize_data(data: dict) -> dict:
    """Рекурсивно обходит все вложенные dict и list,
    конвертирует UUID в строку, всё остальное пропускает как есть.
    """
    def _serialize(value):
        if isinstance(value, UUID):
            return str(value)
        elif isinstance(value, dict):
            return {k: _serialize(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [_serialize(v) for v in value]
        else:
            return value

    return _serialize(data)

def create_access_token(data: dict):
    """Создаем access-токен с коротким сроком действия"""
    # required_fields = ['phone', 'role', 'mxr', 'user_id', 'jti']
    required_fields = ['phone', 'mxr', 'jti', 'active_role', 'accounts']
        
    # Проверяем наличие обязательных полей
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Отсутствующее обязательное поле: {field}")

    # Генерация уникального идентификатора токена
    to_encode = serialize_data(data.copy())
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})

    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(data: dict):
    """Создаёт refresh-токен с более длительным сроком действия"""
    # required_fields = ['phone', 'role', 'mxr', 'user_id', 'jti']
    required_fields = ['phone', 'mxr', 'jti', 'active_role', 'accounts']

    # Проверяем наличие обязательных полей
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Отсутствующее обязательное поле: {field}")

    # Генерация уникального идентификатора токена
    to_encode = serialize_data(data.copy())
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})

    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def store_refresh_token(token_data: dict):
    """Сохраняет refresh‑token в БД"""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    jti = token_data.get("jti")
    role = token_data["active_role"]
    user_id = token_data["accounts"][role]

    try:
        await db_conn.execute_query("""
            INSERT INTO auth.refresh_tokens (jti, user_id, role, expires_at)
            VALUES ($1, $2, $3, $4);
        """, params=(jti, user_id, role, expires_at), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка сохранения refresh token: {e}")
        raise


async def revoke_refresh_token(jti: str):
    """Отмечаем refresh‑token как отозванный в БД"""
    try:
        await db_conn.execute_query("""
            UPDATE auth.refresh_tokens SET revoked = TRUE WHERE jti = $1;
        """, params=(jti,), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка при отзыве refresh token с jti {jti}: {e}")
        raise


# Проверяем, что refresh‑token существует в БД и валиден.
async def verify_refresh_token_db(jti: str):
    try:
        db_result = await db_conn.execute_query("""
            SELECT * FROM auth.refresh_tokens WHERE jti = $1;
        """, params=(jti,))
    except Exception as e:
        logging.error(f"Ошибка при проверке refresh token с jti {jti}: {e}")
        return None
    
    if not db_result:
        return None
    
    token_record = db_result[0]
    if token_record.get("revoked"):
        return None
    
    now = datetime.now(timezone.utc)
    if token_record.get("expires_at") < now:
        return None
    return token_record