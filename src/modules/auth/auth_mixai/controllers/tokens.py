import os
import uuid
from jose import jwt, JWTError
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Cookie, HTTPException, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token, revoke_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS"))
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))

def refresh_tokens(private_router: APIRouter):
    @private_router.post("/refresh")
    async def refresh_tokens_endpoint(refresh_token: str = Cookie(None)):
        """Эндпоинт для обновления токенов.
        Принимает refresh‑токен из куки, проверяет его через базу данных и генерирует новые access и refresh токены.
        """
        if not refresh_token:
            raise HTTPException(status_code=401, detail="Refresh token missing")
        
        try:
            payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
            mxr = payload.get("mxr")
            role = payload.get("role")
            phone = payload.get("phone")
            old_jti = payload.get("jti")
            user_id = payload.get("user_id")
            if phone is None or role is None or mxr is None or old_jti is None or user_id is None:
                raise HTTPException(status_code=401, detail="Неверный payload токена")
        except JWTError:
            raise HTTPException(status_code=401, detail="Неверный refresh токен")
        
        # Проверка refresh токена в БД
        token_query = """
            SELECT * FROM auth.refresh_tokens WHERE jti = $1;
        """
        db_result = await db_conn.execute_query(token_query, params=(old_jti,))
        if not db_result:
            raise HTTPException(status_code=401, detail="Refresh token не найден в базе")
        
        token_record = db_result[0]
        if token_record.get("revoked"):
            raise HTTPException(status_code=401, detail="Refresh token отозван")
        
        now = datetime.now(timezone.utc)
        if token_record.get("expires_at") < now:
            raise HTTPException(status_code=401, detail="Refresh token просрочен")
        
        # Отзываем старый refresh‑token
        await revoke_refresh_token(old_jti)
        
        # Генерируем новый идентификатор и новые токены
        new_jti = str(uuid.uuid4())
        token_data = {"phone": phone, "role": role, "mxr": mxr, "user_id": user_id, "jti": new_jti}
        new_access_token = create_access_token(token_data)
        new_refresh_token = create_refresh_token(token_data)
        
        # Сохраняем новый refresh‑token в БД
        await store_refresh_token(token_data)
        
        # Устанавливаем куки с новыми токенами
        response = Response()
        await set_cookies(response, {"access_token": new_access_token, "refresh_token": new_refresh_token})
        
        return {"message": "Tokens refreshed"}
    
    return private_router
