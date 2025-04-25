from pathlib import Path
from fastapi import APIRouter

from src.a2a.types import AgentCard
from src.a2a.server import A2AServer
from src.modules.clients.agents.agent import AI_assistant
from src.a2a.agent.agent_task_manager import AgentTaskManager

# Читаем и валидируем JSON-описание агента
raw_json = Path("src/modules/clients/agents/.well-known/agent.json").read_text(encoding="utf-8")
agent_card = AgentCard.model_validate_json(raw_json)

# Инициализация основного агента
agent = AI_assistant()

# Создаём сервер
maydan_server = A2AServer(
    # host="0.0.0.0",
    # port=8002,
    endpoint="/",
    agent_card=agent_card,
    task_manager=AgentTaskManager(agent)
)


# # Добавляем health-check эндпоинт
# def agent(agent_router: APIRouter):
#     @agent_router.get("/health")
#     async def health_check():
#         return {"status": "ok"}
#     maydan_server.app.include_router(agent_router)

# ASGI-приложение агента
agent_app = maydan_server.app
