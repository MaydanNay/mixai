import os
import uuid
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

def create_access_token(data: dict):
    required_fields = ['sub', 'role', 'user_id']

    # Проверяем наличие обязательных полей
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Отсутствующее обязательное поле: {field}")

    if 'jti' not in data:
        data['jti'] = str(uuid.uuid4())

    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(data: dict):
    """
    Создаёт refresh-токен с более длительным сроком действия.
    """
    required_fields = ['sub', 'role', 'user_id']

    # Проверяем наличие обязательных полей
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Отсутствующее обязательное поле: {field}")
        
    if 'jti' not in data:
        data['jti'] = str(uuid.uuid4())
    
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def get_current_user_optional(access_token: str = Cookie(None)) -> Optional[Dict]:
    if access_token is None:
        return None
    
    try:
        payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        phone = payload.get("sub")
        role = payload.get("role")
        user_id = payload.get("user_id")
        token_id = payload.get("jti")
        if phone is None or token_id is None or role is None or user_id is None:
            return None
    except JWTError:
        return None
    
    # Выбор таблицы в зависимости от роли пользователя
    if role == "manager":
        user_query = "SELECT * FROM managers_and_businesses.managers WHERE phone = $1;"
    elif role == "business":
        user_query = "SELECT * FROM managers_and_businesses.businesses WHERE phone = $1;"
    else:
        return None
    
    user = await db_conn.execute_query(user_query, params=(phone,))
    if not user or user[0].get("user_id") != token_id:
        return None
    
    user_record = user[0]
    user_dict = dict(user_record)
    user_dict["role"] = role

    return user_dict