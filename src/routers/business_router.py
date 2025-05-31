from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.business_platform.controllers.agent import agent
from src.modules.clients.business_platform.controllers.agent_data import agent_data
from src.modules.clients.business_platform.controllers.connect_crm import connect_crm
from src.modules.clients.business_platform.controllers.social_media import social_media
from src.modules.clients.business_platform.controllers.business_profile import business_profile
from src.modules.clients.business_platform.controllers.business_dashboard import business_dashboard
from src.modules.clients.business_platform.controllers.bussiness_notifications import bussiness_notifications
from src.modules.clients.business_platform.controllers.business_update_profile import business_update_profile
from src.modules.auth.waba.client.controller.waba_mailing import waba_mailing
from src.modules.auth.waba.client.controller.waba_templates import waba_templates

from src.modules.clients.business_platform.controllers.shop import shop

# Создаем экземпляры APIRouter
business_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/business_platform/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html")
])

# Регистрируем маршруты роли business
agent(business_router, templates)
agent_data(business_router, templates)
connect_crm(business_router, templates)
social_media(business_router, templates)
business_profile(business_router, templates)
business_dashboard(business_router, templates)
bussiness_notifications(business_router, templates)
business_update_profile(business_router, templates)

waba_mailing(business_router, templates)
waba_templates(business_router, templates)

shop(business_router, templates)



