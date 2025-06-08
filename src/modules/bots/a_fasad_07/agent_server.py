import logging

from src.a2a.server import A2AServer
from src.modules.bots.foryouflowers.agent import AI_foryouflowers
from src.a2a.agent.agent_task_manager import AgentTaskManager
from src.a2a.types import AgentCapabilities, AgentCard, AgentSkill

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

capabilities = AgentCapabilities(streaming=False)
skill_consults = AgentSkill(
    id="consults",
    name="consults",
    description= "Консультирует по ассортименту a_fasad_07",
)
skill_recommend = AgentSkill(
    id="recommendBouquet",
    name="recommendBouquet",
    description="Рекомендует меню по пожеланиям клиента",
)
skill_order = AgentSkill(
    id="placesAnOrder",
    name="placesAnOrder",
    description="Оформляет заказ",
)
agent_card = AgentCard(
    name="AIConsultant",
    description="Главный агент консультант a_fasad_07",
    url=f"https://mxr.kz/a2a/burbon/",
    version="1.0.0",
    defaultInputModes=AI_foryouflowers.SUPPORTED_CONTENT_TYPES,
    defaultOutputModes=AI_foryouflowers.SUPPORTED_CONTENT_TYPES,
    capabilities=capabilities,
    skills=[skill_consults, skill_recommend, skill_order],
)
consultant_3 = A2AServer(
    agent_card=agent_card,
    task_manager=AgentTaskManager(agent=AI_foryouflowers()),
)