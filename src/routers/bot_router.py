from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.bot.dialog.chat import chat

# Создаем экземпляр APIRouter
bot_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/bot/dialog")

# Подключаем маршруты private
chat(bot_router, templates)