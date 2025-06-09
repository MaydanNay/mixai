from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.mixlink.mixlink import mix_link
from src.modules.mixlink.widgets.shop.shop import shop
from src.modules.mixlink.widgets.block.block import block
from src.modules.mixlink.widgets.text.text import text
from src.modules.mixlink.widgets.youtube.youtube import youtube
from src.modules.mixlink.widgets.links.links import links


# Создаем экземпляр APIRouter
mixlink_router = APIRouter()
templates_chat = Jinja2Templates(directory="src/modules/mixlink")

# Подключаем маршруты private
mix_link(mixlink_router, templates_chat)
shop(mixlink_router, templates_chat)

links(mixlink_router, templates_chat)
block(mixlink_router, templates_chat)
text(mixlink_router, templates_chat)
youtube(mixlink_router, templates_chat)




