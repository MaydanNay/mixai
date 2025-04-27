import logging

from src.a2a.server import A2AServer
from src.modules.bots.agent.agent import AI_consultant
from src.a2a.agent.agent_task_manager import AgentTaskManager
from src.a2a.types import AgentCapabilities, AgentCard, AgentSkill

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

capabilities = AgentCapabilities(streaming=False)
skill_consults = AgentSkill(
    id="consults",
    name="consults",
    description= "Консультирует по магазину For You Flowers",
)
skill_recommend = AgentSkill(
    id="recommendBouquet",
    name="recommendBouquet",
    description="Рекомендует букет по пожеланиям клиента",
)
skill_order = AgentSkill(
    id="placesAnOrder",
    name="placesAnOrder",
    description="Оформляет заказ",
)
agent_card = AgentCard(
    name="AIConsultant",
    description="Главный агент консультант цветочного магазина For You Flowers",
    url=f"https://mxr.kz/a2a/foryouflowers/",
    version="1.0.0",
    defaultInputModes=AI_consultant.SUPPORTED_CONTENT_TYPES,
    defaultOutputModes=AI_consultant.SUPPORTED_CONTENT_TYPES,
    capabilities=capabilities,
    skills=[skill_consults, skill_recommend, skill_order],
)
consultant = A2AServer(
    host = "0.0.0.0",
    port = 8000,
    agent_card=agent_card,
    task_manager=AgentTaskManager(agent=AI_consultant()),
)