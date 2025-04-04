from fastapi import APIRouter

from src.modules.common.private.images import images
from src.modules.common.private.webhook import webhook
from src.modules.auth.controllers.tokens import refresh_tokens
from src.modules.auth.controllers.instagram.auth_instagram import auth_instagram
from src.modules.auth.controllers.instagram.webhook_instagram import webhook_instagram

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
images(private_router)
webhook(private_router)
refresh_tokens(private_router)
auth_instagram(private_router)
webhook_instagram(private_router)

