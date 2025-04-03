import os
import uuid
from fastapi import Cookie
from jose import jwt, JWTError
from typing import Optional, Dict
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 30
SECRET_KEY = os.getenv("SECRET_KEY")

def create_access_token(data: dict):
    required_fields = ['sub', 'role']
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")
    
    if 'id' not in data:
        data['id'] = str(uuid.uuid4())

    if 'jti' not in data:
        data['jti'] = str(uuid.uuid4())

    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(data: dict):
    """
    Создаёт refresh-токен с более длительным сроком действия (например, 30 дней).
    """
    required_fields = ['sub', 'role']
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")
    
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
        token_id = payload.get("jti")
        user_id = payload.get("id")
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

# @router.post("/refresh")
# async def refresh_tokens(refresh_token: str = Cookie(None)):
#     """
#     Эндпоинт для обновления токенов.
#     Принимает refresh-токен из куки, проверяет его и генерирует новые access и refresh токены.
#     """
#     if not refresh_token:
#          raise HTTPException(status_code=401, detail="Refresh token missing")
    
#     try:
#          payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
#          phone = payload.get("sub")
#          role = payload.get("role")
#          token_id = payload.get("jti")
#          if phone is None or token_id is None or role is None:
#              raise HTTPException(status_code=401, detail="Invalid token payload")
#     except JWTError:
#          raise HTTPException(status_code=401, detail="Invalid refresh token")
    
#     # Здесь можно добавить проверку refresh-токена с данными из базы (например, сверка token_id)
    
#     # Генерируем новые токены
#     new_access_token = create_access_token({"sub": phone, "role": role})
#     new_refresh_token = create_refresh_token({"sub": phone, "role": role})
    
#     response = Response()
#     # Устанавливаем куки для новых токенов (пример с 30-дневным сроком действия для обоих)
#     response.set_cookie(key="access_token", value=new_access_token, httponly=True, max_age=60*60*24*30, secure=False, samesite="lax")
#     response.set_cookie(key="refresh_token", value=new_refresh_token, httponly=True, max_age=60*60*24*30, secure=False, samesite="lax")
    
#     return {"message": "Tokens refreshed"}