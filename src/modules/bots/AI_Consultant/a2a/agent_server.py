from src.a2a.types import AgentCard, AgentSkill
from src.a2a.server import A2AServer, TaskManager

from pathlib import Path

# Читаем файл как строку
raw_json = Path("/src/modules/bots/AI_Consultant/a2a/.well-known/agent.json").read_text(encoding="utf-8")

# Валидация и создание модели из JSON-строки
agent_card = AgentCard.model_validate_json(raw_json)

# server = A2AServer(
#     host="0.0.0.0",
#     port=8001,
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
#     name="AIConsultant",
#     url="https://mxr.kz/a2a/foryouflowers",
#     version="1.0.0",
#     description="Главный агент-консультант цветочного магазина For You Flowers",
#     capabilities={"streaming": False, "pushNotifications": False, "stateTransitionHistory": False},
#     authentication={"schemes":["Bearer"], "credentials":None},
#     skills=[
#         AgentSkill(
#             id="consults",
#             name="consults",
#             description="Консультирует по магазину For You Flowers",
#             inputModes=["text"],
#             outputModes=["text"]
#         ),
#         AgentSkill(
#             id="recommendBouquet",
#             name="recommendBouquet",
#             description="Рекомендует букет по пожеланиям клиента и помогает оформить заказ",
#             inputModes=["text"],
#             outputModes=["text"]
#         ),
#         AgentSkill(
#             id="placesAnOrder",
#             name="placesAnOrder",
#             description="Оформляет заказ",
#             inputModes=["text"],
#             outputModes=["text"]
#         ),
#     ],
#     documentationUrl="https://mxr.kz/docs/agent",
#     defaultInputModes=["text"],
#     defaultOutputModes=["text"]
# )