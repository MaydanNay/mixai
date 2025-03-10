import logging
import asyncio
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from routes.webhook import init_routes
from routes.public_images import images
from tests.test_UserMessageHandler import run_test
from AI_pasiflora_specialist.start_ai_pasiflora_specialist import start_ai_pasiflora_specialist
from AI_manager.telegram_bot import AI_manager_main
from services.data_cache import cache_manager
from services.UserMessageHandler import user_message_handler

# Настройка логирования
def logging_process():
    file_handler = logging.FileHandler('.log', encoding='utf-8')
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(pathname)s - %(message)s')
    file_handler.setFormatter(formatter)
    
    logger = logging.getLogger()
    logger.addHandler(file_handler)
    logger.setLevel(logging.INFO)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

# Загрузка переменных окружения
load_dotenv(".env", override=True)

# Инициализация FastAPI
@asynccontextmanager
async def startup(app: FastAPI):
    logging_process()

    if os.getenv("TEST_MODE", "0") == "1":
        asyncio.create_task(run_test())

    # Инициализация маршрутов
    init_routes(app)
    images(app)
    await user_message_handler.start()
    
    # Запуск фоновых задач
    asyncio.create_task(AI_manager_main())
    asyncio.create_task(start_ai_pasiflora_specialist())
    asyncio.create_task(cache_manager.periodic_update())
    
    yield  # Приложение работает
    
    # Код, который выполняется при остановке приложения:
    logging.info("Сервер останавливается.")