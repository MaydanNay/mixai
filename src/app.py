import os
import logging
import uvicorn
from dotenv import load_dotenv
from fastapi.responses import JSONResponse
from fastapi import FastAPI, HTTPException, Request, Response
from starlette.middleware.sessions import SessionMiddleware

from src.server.startup import lifespan
from src.config.logging_config import log
from src.server.middleware.core import core_middleware
from src.server.middleware.exception import handle_exceptions
from src.server.middleware.rate_limit import RateLimitMiddleware
from src.server.middleware.gzip_middleware import gzip_middleware

import jwt
from jwt import ExpiredSignatureError, PyJWTError
from src.modules.auth.auth_mixai.utils.unified_verification import _do_refresh
from fastapi import Cookie

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Запускаем логирование и приложение
log.setup()
app = FastAPI(lifespan=lifespan)

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

@app.middleware("http")
async def refresh_jwt_middleware(request: Request, call_next):
    response = await call_next(request)

    # Пропускаем public-эндпоинты
    public_paths = ("/favicon.ico", "/static/", "/docs", "/openapi.json")
    if any(request.url.path.startswith(p) for p in public_paths):
        return response
    
    # Достаём куки из запроса
    access_token = request.cookies.get("access_token")
    refresh_token = request.cookies.get("refresh_token")

    # Если у нас есть refresh-token, но access протух — обновляем оба
    if refresh_token and access_token:
        try:
            jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        except ExpiredSignatureError:
            try:
                await _do_refresh(response, refresh_token)
            except HTTPException:
                logging.info("Не удалось обновить токен — позволяем downstream получить 401")
        except PyJWTError:
            pass

    # Отдаём response (либо с добавленными куки, либо без изменений)
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code == 429:
        logging.warning(f"[429] {request.client.host} → {request.url}")
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

# SessionMiddleware: настройка сессий
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY"),max_age=604800)

# Настраиваем стандартные middleware
core_middleware(app)

# Добавляем GZip middleware
gzip_middleware(app)

# Добавляем Rate Limit middleware
app.add_middleware(RateLimitMiddleware)

# Регистрируем middleware для обработки исключений как глобальный middleware
app.middleware("http")(handle_exceptions)

#  /\_/\  
# ( o.o )
#  > ^ <
# -Лютик-

if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8000)