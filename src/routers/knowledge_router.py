from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.base.controllers.knowledge import knowledge

# Создаем экземпляры APIRouter
knowledge_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/base/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/clients/project/public/html"),
    FileSystemLoader("src/modules/base/public/html")
])

# Регистрируем маршруты
knowledge(knowledge_router, templates)