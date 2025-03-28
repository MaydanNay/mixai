import os
import uvicorn
from fastapi import FastAPI
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from src.server.startup import startup
from src.config.logging_config import log

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Запускаем логирование и приложение
log.setup()
app = FastAPI(lifespan=startup)
# app.add_middleware(CORSMiddleware, allow_origins=["*"])

# Добавляем middleware для обработки CORS, чтобы фронтенд мог обращаться к серверу
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене укажите конкретный origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY"), max_age=604800)

#  /\_/\  
# ( o.o )
#  > ^ <
# -Лютик-

if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8080)