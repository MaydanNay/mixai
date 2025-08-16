from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.manager_platform.controllers.manager_dashboard import manager_dashboard

# Создаем экземпляр APIRouter
manager_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/manager_platform/public/html")

# Перекрываем loader, чтобы он искал сразу в двух папках
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/mixlink"),
])

# Регистрируем маршруты для роли manager
manager_dashboard(manager_router, templates)
