from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.bot.views.controllers.update_assistant import update_assistant

# Создаем экземпляр APIRouter
bot_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/bot/views/public/html")

# Подключаем маршруты private
update_assistant(bot_router, templates)