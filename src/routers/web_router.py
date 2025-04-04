from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.web.controllers.home import home

# Создаем экземпляр APIRouter
web_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/web/public/html")

# Регистрируем маршруты web
home(web_router, templates)




