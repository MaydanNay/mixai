from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.client.admin_platform.controllers.create_bot import bot

# Создаем экземпляр APIRouter
admin_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/client/admin_platform/html")

# Регистрируем маршруты роли admin
bot(admin_router)



