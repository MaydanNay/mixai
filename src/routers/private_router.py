from fastapi import APIRouter

from src.routers.private.images import images
from src.routers.private.poster_webhook import poster_webhook
from src.routers.private.whatsapp_webhook import webhook_whatsapp
from src.routers.private.instagram_webhook import webhook_instagram

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
images(private_router)
poster_webhook(private_router)
webhook_whatsapp(private_router)
webhook_instagram(private_router)
