import json
from pathlib import Path
from typing import AsyncGenerator, Union
from src.a2a.types import (
    Message,
    TextPart,
    A2AClientHTTPError,
    A2AClientJSONError,
    SendTaskStreamingRequest,
)
from src.a2a.client import A2AClient, A2ACardResolver
from src.a2a.types import AgentCard

async def call_agent(
    agent_b_card: Union[AgentCard, str],
    message: str,
    session_id: str,
    task_id: str
) -> AsyncGenerator[str, None]:
    """
    Посылает задачу агенту и возвращает финальный ответ по SSE-стриму.
    Вместо URL принимает либо уже распарсенный AgentCard, либо путь к файлу JSON.
    """
    # Если передали строку — считаем, что это путь к agent.json
    if isinstance(agent_b_card, str):
        raw = Path(agent_b_card).read_text(encoding="utf-8")
        agent_card = AgentCard.model_validate_json(raw)
    else:
        agent_card = agent_b_card

    # Резолвим URL для sendSubscribe из карточки
    resolver = A2ACardResolver(agent_card)
    subscribe_url = resolver.get_service_url("subscribe")  # или .get_subscribe_url()

    client = A2AClient(subscribe_url)

    request = SendTaskStreamingRequest(
        id="req-" + task_id,
        params={
            "id": task_id,
            "sessionId": session_id,
            "message": Message(role="user", parts=[TextPart(text=message)]),
            "acceptedInputModes": ["text"],
            "acceptedOutputModes": ["text/plain"],
        },
    )

    try:
        async for event in client.send_task_streaming(request):
            if event.result and event.result.message:
                part = event.result.message.parts[0]
                if isinstance(part, TextPart):
                    yield part.text
    except A2AClientHTTPError as e:
        raise RuntimeError(f"HTTP error in A2AClient: {e}") from e
    except A2AClientJSONError as e:
        raise RuntimeError(f"JSON error in A2AClient: {e}") from e



















# import json
# from typing import AsyncGenerator
# from src.a2a.types import (
#     Message,
#     TextPart, 
#     DataPart,
#     A2AClientHTTPError, 
#     A2AClientJSONError, 
#     TaskArtifactUpdateEvent, 
#     SendTaskStreamingRequest
# )
# from src.a2a.client import A2AClient, A2ACardResolver

# async def call_agent(agent_b_card_url: str, message: str, session_id: str, task_id: str) -> AsyncGenerator[str, None]:
#     """Посылает задачу агенту и возвращает финальный ответ, собирая SSE-стрим.
#     """
#     # Инициализируем клиента по URL или карточке агента
#     client = A2AClient(agent_b_card_url)

#     # Формируем StreamingRequest с нужными параметрами
#     request = SendTaskStreamingRequest(
#         id="req-" + task_id,
#         params={
#             "id": task_id,
#             "sessionId": session_id,
#             "message": Message(role="user", parts=[TextPart(text=message)]),
#             "acceptedInputModes": ["text"],
#             "acceptedOutputModes": ["text/plain"],
#         },
#     )
#     # Собираем ответ по частям
#     full_reply = []
#     try:
#         async for event in client.send_task_streaming(request):
#             if event.result and event.result.message:
#                 part = event.result.message.parts[0]
#                 if isinstance(part, TextPart):
#                     # full_reply.append(part.text)
#                     yield part.text
#         # return "".join(full_reply)
#     except A2AClientHTTPError as e:
#         raise Exception(f"Ошибка HTTP: {e}") from e
#     except A2AClientJSONError as e:
#         raise Exception(f"Ошибка JSON: {e}") from e