import os
import uvicorn
from pathlib import Path
from fastapi import FastAPI
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from src.server.startup import lifespan
from src.config.logging_config import log
from src.server.middleware.core import core_middleware
from src.server.middleware.exception import handle_exceptions
from src.server.middleware.rate_limit import RateLimitMiddleware
from src.server.middleware.gzip_middleware import gzip_middleware

# Новые импорты: sub-apps агентов
from src.modules.clients.agents.agent_server import agent_app as maydan_app
from src.modules.bots.AI_Consultant.a2a.agent_server import agent_app as flowers_app

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Запускаем логирование и приложение
log.setup()
app = FastAPI(lifespan=lifespan)

# Монтируем A2A-агентов на нужные префиксы
app.mount("/a2a/maydan", maydan_app, name="maydan")
app.mount("/a2a/foryouflowers", flowers_app, name="for-you-flowers")

# Монтируем .well-known для конкретного агента
well_known_dir = Path(__file__).parent / "src/modules/bots/AI_Consultant/a2a/.well-known"
app.mount(
    "/a2a/foryouflowers/.well-known",
    StaticFiles(directory=str(well_known_dir)),
    name="flowers_well_known"
)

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
    uvicorn.run(app, host="0.0.0.0", port=8080)