from pathlib import Path
from fastapi.responses import JSONResponse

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
    endpoint="/",
    agent_card=agent_card,
    task_manager=AgentTaskManager(agent)
)

# Определите асинхронную функцию для маршрута
async def health_check(request):
    return JSONResponse({"status": "ok"})

# Добавьте маршрут к приложению Starlette
maydan_server.app.add_route("/health", health_check, methods=["GET"])

# ASGI-приложение агента
agent_app = maydan_server.app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(agent_app, host="0.0.0.0", port=8001)