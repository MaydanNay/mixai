from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.web.controllers.home import home

# Создаем экземпляр APIRouter
web_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/web/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/web/html"),
    FileSystemLoader("src/modules/client/business_platform/html"),
    FileSystemLoader("src/modules/client/manager_platform/html")
])

# Регистрируем маршруты web
home(web_router, templates)




