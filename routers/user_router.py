from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.clients.user_platform.controllers.user_profile import user_profile
from src.modules.clients.user_platform.controllers.user_dashboard import user_dashboard
from src.modules.clients.user_platform.controllers.user_notifications import user_notifications
from src.modules.clients.user_platform.controllers.user_update_profile import user_update_profile

# Создаем экземпляры APIRouter
user_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/user_platform/public/html")

# Регистрируем маршруты роли business
user_profile(user_router, templates)
user_dashboard(user_router, templates)
user_notifications(user_router, templates)
user_update_profile(user_router, templates)
