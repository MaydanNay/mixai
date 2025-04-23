from src.a2a.types import AgentCard, AgentSkill
from src.a2a.server import A2AServer, TaskManager

from pathlib import Path

# Читаем файл как строку
raw_json = Path("/src/modules/clients/agents/a2a/.well-known/agent.json").read_text(encoding="utf-8")

# Валидация и создание модели из JSON-строки
agent_card = AgentCard.model_validate_json(raw_json)


# server = A2AServer(
#     host="0.0.0.0",
#     port=8002,
#     endpoint="/",
#     agent_card=agent_card,
#     task_manager=TaskManager()
# )
# server.start()


# Создаём сервер, но не стартуем его
server = A2AServer(
    host=None,        # хост/порт игнорируются при встраивании
    port=None,
    endpoint="/",     # корневой путь внутри своего sub-app
    agent_card=agent_card,
    task_manager=TaskManager()
)

# ASGI-приложение агента
agent_app = server.app

# agent_card = AgentCard(
#     name="AISupport",
#     url="https://mxr.kz/a2a/maydan",
#     version="1.0.0",
#     description="Агент помощник пользователя maydan",
#     capabilities={"streaming": False, "pushNotifications": False, "stateTransitionHistory": False},
#     authentication={"schemes":["Bearer"], "credentials":None},
#     skills=[],
#     documentationUrl="https://mxr.kz/docs/agent/maydan",
#     defaultInputModes=["text"],
#     defaultOutputModes=["text"]
# )