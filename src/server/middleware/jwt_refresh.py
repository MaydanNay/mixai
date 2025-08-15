import os
import logging
import jwt
from jwt import ExpiredSignatureError, PyJWTError
from fastapi import Request, HTTPException

from src.modules.auth.auth_mixai.utils.unified_verification import _do_refresh

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

PUBLIC_PATHS = (
    "/chat", "/calendar", "/common", "/web", "/auth",
    "/user", "/manager", "/business", "/mixlink", "/uploads_business",
    "/uploads_manager", "/uploads", "/download", "/favicon.ico",
)

async def jwt_refresh_middleware(request: Request, call_next):
    response = await call_next(request)

    # Пропускаем public-эндпоинты
    if any(request.url.path.startswith(p) for p in PUBLIC_PATHS):
        return response

    # Достаём куки из запроса
    access_token  = request.cookies.get("access_token")
    refresh_token = request.cookies.get("refresh_token")

    # Если есть refresh-token, но access-token протух - обновляем оба
    if refresh_token and access_token:
        try:
            jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        except ExpiredSignatureError:
            try:
                await _do_refresh(response, refresh_token)
            except HTTPException:
                logging.info("Не удалось обновить токен - downstream получит 401")
        except PyJWTError:
            pass

    return response
