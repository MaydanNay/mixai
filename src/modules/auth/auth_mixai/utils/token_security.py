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
    serialized = {}
    for key, value in data.items():
        if isinstance(value, UUID):
            serialized[key] = str(value)
        else:
            serialized[key] = value
    return serialized

def create_access_token(data: dict):
    """Создаем access-токен с коротким сроком действия"""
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
    """Создаёт refresh-токен с более длительным сроком действия"""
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
    """Сохраняет refresh‑token в БД"""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    jti = token_data.get("jti")
    user_id = token_data.get("user_id")
    role = token_data.get("role")

    # Сохраняем в БД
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


#  Проверяем, что refresh‑token существует в БД и валиден.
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


async def get_current_user_optional(response: Response, access_token: str = Cookie(None), refresh_token: str = Cookie(None),) -> Optional[Dict]:
    """Проверяем токен доступа и извлекаем информацию о пользователе"""
    payload = None

    if access_token:
        try:
            payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        except ExpiredSignatureError:
            if not refresh_token:
                return None
            try:
                logging.info(f"access_token истек, генерируем refresh")
                old = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
            except PyJWTError:
                return None
            
            old_jti = old.get("jti")
            phone = old.get("phone")
            role = old.get("role")
            mxr = old.get("mxr")
            user_id = old.get("user_id")
            if None in (old_jti, phone, role, mxr, user_id):
                return None
    
            # проверяем в БД
            token_record = await verify_refresh_token_db(old_jti)
            if not token_record:
                return None
            
            # отзываем старый и создаём новый batch
            await revoke_refresh_token(old_jti)
            new_jti = str(uuid4())
            data = {
                "jti": new_jti,
                "phone": phone,
                "role": role,
                "mxr": mxr,
                "user_id": user_id
            }
            new_access = create_access_token(data)
            new_refresh = create_refresh_token(data)
            await store_refresh_token(data)

            # ставим куки
            await set_cookies(response, {"access_token":  new_access, "refresh_token": new_refresh})

            # берём payload уже из нового токена
            payload = jwt.decode(new_access, SECRET_KEY, algorithms=[ALGORITHM])
        except PyJWTError:
            return None
    else:
        # нет access_token совсем
        return None

    # теперь payload точно есть
    phone = payload.get("phone")
    role = payload.get("role")
    mxr = payload.get("mxr")
    user_id = payload.get("user_id")
    if None in (phone, role, mxr, user_id):
        return None

    # выбираем таблицу по роли
    if role == "manager":
        query = "SELECT * FROM managers_and_businesses.managers WHERE manager_phone = $1;"
    elif role == "business":
        query = "SELECT * FROM managers_and_businesses.businesses WHERE business_phone = $1;"
    else:
        return None
    
    # Выполнение запроса к БД
    try:
        rows = await db_conn.execute_query(query, params=(phone,))
    except Exception as e:
        logging.error(f"Ошибка при получении данных пользователя с phone {phone}: {e}")
        return None 
    if not rows or str(rows[0].get(f"{role}_id")) != user_id:
        return None
    
    # Проверка соответствия токена в БД
    user = dict(rows[0])
    user["role"] = role
    # logging.info(f"[ПРОВЕРКА] user_dict: {json.dumps(user_dict, indent=4, ensure_ascii=False, default=str)}")

    return user