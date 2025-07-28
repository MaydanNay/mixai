import os
import logging
from threading import Thread
import uvicorn
from dotenv import load_dotenv
from fastapi.responses import JSONResponse
from fastapi import FastAPI, HTTPException, Request
from starlette.middleware.sessions import SessionMiddleware

from src.modules.auth.whatsapp.whatsapp import init_whatsapp, whatsapp_listener
from src.server.startup import lifespan
from src.config.logging_config import log
from src.server.middleware.core import core_middleware
from src.server.middleware.exception import handle_exceptions
from src.server.middleware.rate_limit import RateLimitMiddleware
from src.server.middleware.gzip_middleware import gzip_middleware
from src.server.middleware.jwt_refresh import jwt_refresh_middleware

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

# Запускаем логирование и приложение
log.setup()
app = FastAPI(lifespan=lifespan)

@app.on_event("startup")
def startup_event():
    # инициализируем WS и слушатель в фоне
    Thread(target=init_whatsapp, daemon=True).start()
    Thread(target=whatsapp_listener, daemon=True).start()

# Регистрируем JWT‑refresh middleware
app.middleware("http")(jwt_refresh_middleware)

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