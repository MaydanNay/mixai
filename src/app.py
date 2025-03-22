import os
import uvicorn
from fastapi import FastAPI
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from config.logging_config import log

from src.startup import startup

# Загрузка переменных окружения
load_dotenv('config/.env', override=True)

# Устанавливаем переменную окружения для подавления предупреждения passlib
os.environ['PASSLIB_IGNORE_BCRYPT_VERSION'] = '1'

# Запускаем логирование и приложение
log.setup()
app = FastAPI(lifespan=startup)
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY"), max_age=604800)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
)

#  /\_/\  
# ( o.o )
#  > ^ <
# -Лютик-

if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8080)