from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.mixlink.mixlink import mix_link

# Создаем экземпляр APIRouter
mixlink_router = APIRouter()
templates_chat = Jinja2Templates(directory="src/modules/mixlink")

# Подключаем маршруты private
mix_link(mixlink_router, templates_chat)
