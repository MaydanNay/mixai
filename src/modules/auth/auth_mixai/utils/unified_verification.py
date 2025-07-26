
# unified_verification.py

import os
import jwt
import json
import logging
from uuid import uuid4
from typing import Optional, Dict
from jwt import PyJWTError, ExpiredSignatureError
from fastapi import Cookie, HTTPException, Response, status

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import (
    verify_refresh_token_db,
    revoke_refresh_token,
    create_access_token,
    create_refresh_token,
    store_refresh_token,
)

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

# Общая функция refresh-а
async def _do_refresh(response: Response, refresh_token: str) -> Dict:
    try:
        old = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    old_jti = old.get("jti")
    phone = old.get("phone")
    role = old.get("role")
    mxr = old.get("mxr")
    user_id = old.get("user_id")
    if None in (old_jti, phone, role, mxr, user_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    if not await verify_refresh_token_db(old_jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    await revoke_refresh_token(old_jti)
    new_jti = str(uuid4())
    data = {"jti": new_jti, "phone": phone, "role": role, "mxr": mxr, "user_id": user_id}

    new_access = create_access_token(data)
    new_refresh = create_refresh_token(data)
    await store_refresh_token(data)
    await set_cookies(response, {"access_token": new_access, "refresh_token": new_refresh})

    return jwt.decode(new_access, SECRET_KEY, algorithms=[ALGORITHM])

# Универсальная точка входа
async def get_current_entity(
    response: Response,
    access_token: Optional[str] = Cookie(None),
    refresh_token: Optional[str] = Cookie(None),
) -> Optional[Dict]:
    """
    Возвращает словарь с данными того, кто зашёл: user, business или manager.
    По полю `role` внутри JWT выбирает нужную таблицу и ключи для сравнения.
    """
    if not access_token and not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    # 1) Декодим токен или делаем рефреш
    try:
        if access_token:
            payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        else:
            payload = await _do_refresh(response, refresh_token)
    except ExpiredSignatureError:
        payload = await _do_refresh(response, refresh_token)
    except PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    # 2) Проверяем, что payload валидный
    phone = payload.get("phone")
    role = payload.get("role")
    mxr = payload.get("mxr")
    user_id = payload.get("user_id")
    if None in (phone, role, mxr, user_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    # 3) Для каждой роли определяем, с какой таблицей и колонками работать
    config = {
        "user":     {"table": "role.users",      "phone_col": "user_phone",     "id_col": "user_id"},
        "business": {"table": "role.businesses","phone_col": "business_phone", "id_col": f"{role}_id"},
        "manager":  {"table": "role.managers",   "phone_col": "manager_phone",  "id_col": f"{role}_id"},
    }
    if role not in config:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    table     = config[role]["table"]
    phone_col = config[role]["phone_col"]
    id_col    = config[role]["id_col"]

    # 4) Запрашиваем из БД по телефону
    try:
        rows = await db_conn.execute_query(
            f"SELECT * FROM {table} WHERE {phone_col} = $1;",
            params=(phone,),
        )
    except Exception as e:
        logging.error(f"Ошибка при получении данных для role={role}, phone={phone}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # 5) Сравниваем поля и возвращаем
    if not rows or str(rows[0].get(id_col)) != user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    entity = dict(rows[0])
    entity["role"] = role
    logging.info(f"[ПРОВЕРКА] {role}: {json.dumps(entity, ensure_ascii=False, default=str)}")

    return entity

# Полезный optional вариант
async def get_optional_entity(
    response: Response,
    access_token: Optional[str] = Cookie(None),
    refresh_token: Optional[str] = Cookie(None),
) -> Optional[Dict]:
    try:
        return await get_current_entity(response, access_token, refresh_token)
    except HTTPException:
        return None
