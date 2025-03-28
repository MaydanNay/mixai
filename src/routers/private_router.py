from fastapi import APIRouter

from src.modules.common.private.images import images
from src.modules.common.private.webhook import webhook

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
webhook(private_router)
images(private_router)