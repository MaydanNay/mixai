from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.common.notifications.controllers.bussiness_notifications import bussiness_notifications

# Создаем экземпляры APIRouter
notifications_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/common/notifications/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/common/notifications/public/html"),
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/mixlink")
])

# Регистрируем маршруты уведомлений
bussiness_notifications(notifications_router, templates)