from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.project.controllers.agent_main import agent_main

# Создаем экземпляры APIRouter
project_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/project/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/clients/project/public/html"),
    FileSystemLoader("src/modules/mixlink")
])

# Регистрируем маршруты
agent_main(project_router, templates)