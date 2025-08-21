from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.business_platform.controllers.agent import agent
from src.modules.clients.business_platform.controllers.agent_knowledge import agent_knowledge
from src.modules.auth.waba.client.controller.waba_mailing import waba_mailing
from src.modules.auth.waba.client.controller.waba_templates import waba_templates
from src.modules.clients.business_platform.controllers.agent_data import agent_data
from src.modules.clients.business_platform.controllers.connect_crm import connect_crm
from src.modules.clients.business_platform.controllers.social_media import social_media
from src.modules.clients.business_platform.controllers.business_profile import business_profile
from src.modules.clients.business_platform.controllers.agent_instructions import agent_instructions
from src.modules.clients.business_platform.controllers.bussiness_notifications import bussiness_notifications
from src.modules.clients.business_platform.controllers.business_update_profile import business_update_profile

# Создаем экземпляры APIRouter
business_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/business_platform/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/mixlink")
])

# Регистрируем маршруты роли business
business_profile(business_router, templates)
bussiness_notifications(business_router, templates)
business_update_profile(business_router, templates)

agent_data(business_router, templates)
agent_instructions(business_router, templates)
agent_knowledge(business_router, templates)
agent(business_router, templates)

connect_crm(business_router, templates)
social_media(business_router, templates)

waba_mailing(business_router, templates)
waba_templates(business_router, templates)


