from fastapi import APIRouter

from src.routers.private.images import images
from routers.private.instagram_webhook import webhook_instagram
from src.routers.private.poster_webhook import poster_webhook

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
images(private_router)
poster_webhook(private_router)
webhook_instagram(private_router)