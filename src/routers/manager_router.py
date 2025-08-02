from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.manager_platform.controllers.manager_profile import manager_profile
from src.modules.clients.manager_platform.controllers.manager_dashboard import manager_dashboard
from src.modules.clients.manager_platform.controllers.manager_notifications import manager_notifications
from src.modules.clients.manager_platform.controllers.manager_update_profile import manager_update_profile

# Создаем экземпляр APIRouter
manager_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/manager_platform/public/html")

# Перекрываем loader, чтобы он искал сразу в двух папках
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/mixlink"),
])

# Регистрируем маршруты для роли manager
manager_profile(manager_router, templates)
manager_dashboard(manager_router, templates)
manager_update_profile(manager_router, templates)
manager_notifications(manager_router, templates)

