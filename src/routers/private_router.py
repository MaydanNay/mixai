from fastapi import APIRouter

from src.routers.private.images import images
from src.routers.private.webhook import webhook
from src.modules.connections.instagram.webhook_instagram import webhook_instagram

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
images(private_router)
webhook(private_router)
webhook_instagram(private_router)

