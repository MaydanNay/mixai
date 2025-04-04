from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.client.business_platform.controllers.business_profile import business_profile
from src.modules.client.business_platform.controllers.business_dashboard import business_dashboard
from src.modules.client.business_platform.controllers.bussiness_notifications import bussiness_notifications

# Создаем экземпляры APIRouter
business_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/client/business_platform/public/html")

# Регистрируем маршруты роли business
business_profile(business_router, templates)
business_dashboard(business_router, templates)
bussiness_notifications(business_router, templates)
