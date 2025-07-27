import os
import jwt
import uuid
from jwt import PyJWTError
from fastapi import APIRouter, Cookie, HTTPException, Response

from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token, revoke_refresh_token, verify_refresh_token_db

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS"))
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))

def refresh_tokens(private_router: APIRouter):
    @private_router.post("/refresh")
    async def refresh_tokens_endpoint(response: Response, refresh_token: str = Cookie(None)):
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
            if None in (old_jti, phone, role, mxr, user_id):
                raise HTTPException(status_code=401, detail="Неверный payload токена")
        except PyJWTError:
            raise HTTPException(status_code=401, detail="Неверный refresh токен")
        
        # Проверка refresh токена в БД
        token_record = await verify_refresh_token_db(old_jti)
        if not token_record:
            raise HTTPException(status_code=401, detail="Refresh token revoked or expired")
        
        # Отзываем старый refresh‑token
        await revoke_refresh_token(old_jti)
        
        # Генерируем новый идентификатор и новые токены
        new_jti = str(uuid.uuid4())
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": new_jti,
            "active_role": role,
            "accounts": {
                "user": user_id,
                "business": None,
                "manager": None,
            }
        }
        new_access_token = create_access_token(token_data)
        new_refresh_token = create_refresh_token(token_data)
        
        # Сохраняем новый refresh‑token в БД
        await store_refresh_token(token_data)
        
        # Устанавливаем куки с новыми токенами
        await set_cookies(response, {"access_token": new_access_token, "refresh_token": new_refresh_token, "role": role})
        
        return {"message": "Tokens refreshed"}
    
    return private_router
