from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.clients.web.controllers.home import home

# Создаем экземпляр APIRouter
web_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/web/public/html")

# Регистрируем маршруты web
home(web_router, templates)




