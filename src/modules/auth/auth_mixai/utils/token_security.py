import os
import json
import logging
from uuid import UUID
from fastapi import Cookie
from jose import jwt, JWTError
from typing import Optional, Dict
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS"))
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))

def serialize_data(data: dict) -> dict:
    serialized = {}
    for key, value in data.items():
        if isinstance(value, UUID):
            serialized[key] = str(value)
        else:
            serialized[key] = value
    return serialized


def create_access_token(data: dict):
    """Создаем access-токен с коротким сроком действия
    """
    required_fields = ['phone', 'role', 'mxr', 'user_id', 'jti']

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
    """Создаёт refresh-токен с более длительным сроком действия
    """
    required_fields = ['phone', 'role', 'mxr', 'user_id', 'jti']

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
    """Сохраняет refresh‑token в БД.
    """
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    jti = token_data.get("jti")
    user_id = token_data.get("user_id")
    role = token_data.get("role")

    # Сохраняем в БД
    insert_query = """
        INSERT INTO auth.refresh_tokens (jti, user_id, role, expires_at)
        VALUES ($1, $2, $3, $4);
    """
    try:
        await db_conn.execute_query(insert_query, params=(jti, user_id, role, expires_at), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка сохранения refresh token: {e}")
        raise


async def revoke_refresh_token(jti: str):
    """Отмечаем refresh‑token как отозванный в БД
    """
    update_query = """
        UPDATE auth.refresh_tokens SET revoked = TRUE WHERE jti = $1;
    """
    try:
        await db_conn.execute_query(update_query, params=(jti,), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка при отзыве refresh token с jti {jti}: {e}")
        raise


#  Проверяем, что refresh‑token существует в БД и валиден.
async def verify_refresh_token_db(jti: str):
    token_query = """
        SELECT * FROM auth.refresh_tokens WHERE jti = $1;
    """
    try:
        db_result = await db_conn.execute_query(token_query, params=(jti,))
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


async def get_current_user_optional(access_token: str = Cookie(None)) -> Optional[Dict]:
    """Проверяем токен доступа и извлекаем информацию о пользователе
    """
    if access_token is None:
        return None
    try:
        payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        mxr = payload.get("mxr")
        role = payload.get("role")
        phone = payload.get("phone")
        user_id = payload.get("user_id")
        if phone is None or role is None or user_id is None or mxr is None:
            return None
    except JWTError:
        return None
    
    # Выбор таблицы в зависимости от роли пользователя
    if role == "manager":
        user_query = f"""
            SELECT * FROM managers_and_businesses.managers WHERE {role}_phone = $1;
        """
    elif role == "business":
        user_query = f"""
            SELECT * FROM managers_and_businesses.businesses WHERE {role}_phone = $1;
        """
    else:
        return None
    
    # Выполнение запроса к БД
    try:
        user = await db_conn.execute_query(user_query, params=(phone,))
    except Exception as e:
        logging.error(f"Ошибка при получении данных пользователя с phone {phone}: {e}")
        return None 
    if not user or str(user[0].get(f"{role}_id")) != user_id:
        return None
    
    # Проверка соответствия токена в БД
    user_record = user[0]
    user_dict = dict(user_record)
    user_dict["role"] = role
    logging.info(f"[ПРОВЕРКА] user_dict: {json.dumps(user_dict, indent=4, ensure_ascii=False, default=str)}")

    return user_dict