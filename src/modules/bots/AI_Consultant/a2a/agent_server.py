from pathlib import Path

from src.a2a.types import AgentCard
from src.a2a.server import A2AServer
from src.a2a.agent.agent_task_manager import AgentTaskManager
from src.modules.bots.AI_Consultant.AI_consultant import AI_consultant

# Читаем и валидируем JSON-описание агента
raw_json = Path("src/modules/bots/AI_Consultant/a2a/.well-known/agent.json").read_text(encoding="utf-8")
agent_card = AgentCard.model_validate_json(raw_json)

# Инициализация основного агента
agent = AI_consultant()

# Создаём сервер, но не стартуем его
foryouflowers_server = A2AServer(
    # host="0.0.0.0",
    # port=8001,
    endpoint="/a2a/foryouflowers",
    agent_card=agent_card,
    task_manager=AgentTaskManager(agent)
)

# Добавляем health-check эндпоинт
from fastapi import APIRouter
router = APIRouter()
@router.get("/health")
async def health_check():
    return {"status": "ok"}
foryouflowers_server.app.include_router(router)

# ASGI-приложение агента
agent_app = foryouflowers_server.app