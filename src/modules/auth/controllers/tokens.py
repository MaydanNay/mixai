import os
from jose import jwt, JWTError
from fastapi import APIRouter, Cookie, HTTPException, Response

from src.modules.auth.utils.cookie_utils import set_cookies
from src.modules.auth.utils.token_security import create_access_token, create_refresh_token

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")
REFRESH_TOKEN_EXPIRE_DAYS = os.getenv("REFRESH_TOKEN_EXPIRE_DAYS")
ACCESS_TOKEN_EXPIRE_MINUTES = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")

def refresh_tokens(private_router: APIRouter):
    @private_router.post("/refresh")
    async def refresh_tokens(refresh_token: str = Cookie(None)):
        """
        Эндпоинт для обновления токенов.
        Принимает refresh-токен из куки, проверяет его и генерирует новые access и refresh токены.
        """
        if not refresh_token:
            raise HTTPException(status_code=401, detail="Refresh token missing")
        
        try:
            payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
            phone = payload.get("sub")
            role = payload.get("role")
            token_id = payload.get("jti")
            if phone is None or token_id is None or role is None:
                raise HTTPException(status_code=401, detail="Неверный payload токена")
        except JWTError:
            raise HTTPException(status_code=401, detail="Неверный refresh токен")
        
        # Здесь можно добавить проверку refresh-токена с данными из базы (например, сверка token_id)
        
        # Генерируем новые токены
        new_access_token = create_access_token({"sub": phone, "role": role})
        new_refresh_token = create_refresh_token({"sub": phone, "role": role})
        
        response = Response()

        # Устанавливаем куки для новых токенов
        # response.set_cookie(key="access_token", value=new_access_token, httponly=True, max_age=60*60*24*30, secure=False, samesite="lax")
        # response.set_cookie(key="refresh_token", value=new_refresh_token, httponly=True, max_age=60*60*24*30, secure=False, samesite="lax")
        await set_cookies(response, {"access_token": new_access_token})
        await set_cookies(response, {"refresh_token": new_refresh_token})

        
        return {"message": "Tokens refreshed"}
