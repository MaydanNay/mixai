from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.mixlink.mixlink import mix_link
from src.modules.mixlink.widgets.block.block import block

# Создаем экземпляр APIRouter
mixlink_router = APIRouter()
templates_chat = Jinja2Templates(directory="src/modules/mixlink")

# Подключаем маршруты private
mix_link(mixlink_router, templates_chat)

block(mixlink_router, templates_chat)

