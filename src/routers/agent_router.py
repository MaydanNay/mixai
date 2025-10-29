from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.business_platform.controllers.agent import agent
from src.modules.clients.business_platform.controllers.agent_data import agent_data
from src.modules.clients.business_platform.controllers.agent_skills import agent_skills
from src.modules.clients.business_platform.controllers.agent_access import agent_access
from src.modules.clients.business_platform.controllers.agent_knowledge import agent_knowledge
from src.modules.clients.community_agents.public.controllers.start import community_agents_router
from src.modules.clients.community_agents.public.controllers.store_agents import store_agents_router
from src.modules.clients.community_agents.public.controllers.autocreate import autocreate_router
from src.modules.clients.business_platform.controllers.agent_instructions import agent_instructions

# Создаем экземпляры APIRouter
agent_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/clients/business_platform/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
    FileSystemLoader("src/modules/clients/community_agents/public/html"),
])

# Регистрируем маршруты
agent_data(agent_router, templates)
agent_instructions(agent_router, templates)
agent_knowledge(agent_router, templates)
agent_skills(agent_router, templates)
agent_access(agent_router, templates)
agent(agent_router, templates)

community_agents_router(agent_router, templates)
store_agents_router(agent_router, templates)
autocreate_router(agent_router, templates)
