from fastapi import APIRouter

from web.shared.public.home import home
from web.admin_office.auth_bot import bot
from src.routers.images import images
from src.routers.webhook import webhook

# Создаем экземпляр APIRouter
router = APIRouter()

# Подключаем маршруты
webhook(router)
images(router)

# Публичные маршруты
home(router)
bot(router)
