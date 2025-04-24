import json
from typing import AsyncGenerator
from src.a2a.types import (
    Message,
    TextPart, 
    DataPart,
    A2AClientHTTPError, 
    A2AClientJSONError, 
    TaskArtifactUpdateEvent, 
    SendTaskStreamingRequest
)
from src.a2a.client import A2AClient, A2ACardResolver

async def call_agent(agent_b_card_url: str, message: str, session_id: str, task_id: str) -> AsyncGenerator[str, None]:
    """Посылает задачу агенту и возвращает финальный ответ, собирая SSE-стрим.
    """
    # Инициализируем клиента по URL или карточке агента
    client = A2AClient(agent_b_card_url)

    # Формируем StreamingRequest с нужными параметрами
    request = SendTaskStreamingRequest(
        id="req-" + task_id,
        params={
            "id": task_id,
            "sessionId": session_id,
            "message": Message(role="agent", parts=[TextPart(text=message)]),
            "acceptedInputModes": ["text"],
            "acceptedOutputModes": ["text/plain"],
        },
    )
    # Собираем ответ по частям
    full_reply = []
    try:
        async for event in client.send_task_streaming(request):
            if event.result and event.result.message:
                part = event.result.message.parts[0]
                if isinstance(part, TextPart):
                    # full_reply.append(part.text)
                    yield part.text
        # return "".join(full_reply)
    except A2AClientHTTPError as e:
        raise Exception(f"Ошибка HTTP: {e}") from e
    except A2AClientJSONError as e:
        raise Exception(f"Ошибка JSON: {e}") from e
    



# async def call_agent_simple(agent_b_card_url: str, message: str, session_id: str, task_id: str) -> str:
#     client = A2AClient(agent_b_card_url)
#     request = SendTaskStreamingRequest(
#         id="req-" + task_id,
#         params={
#             "id": task_id,
#             "sessionId": session_id,
#             "message": Message(role="user", parts=[TextPart(text=message)]),
#             "acceptedInputModes": ["text"],
#             "acceptedOutputModes": ["text/plain", "application/json"],  # Добавлен JSON
#         },
#     )
#     full_reply = []
#     try:
#         async for event in client.send_task_streaming(request):
#             if event.result:
#                 if hasattr(event.result, 'message') and event.result.message:
#                     for part in event.result.message.parts:
#                         if isinstance(part, TextPart):
#                             full_reply.append(part.text)
#                         elif isinstance(part, DataPart):
#                             data = json.loads(part.data)
#                             full_reply.append(f"[Данные: {data}]")
#                 elif isinstance(event.result, TaskArtifactUpdateEvent):
#                     artifact = event.result.artifact
#                     full_reply.append(f"[Артефакт: {artifact}]")
#         return "".join(full_reply)
#     except A2AClientHTTPError as e:
#         raise Exception(f"Ошибка HTTP: {e}") from e
#     except A2AClientJSONError as e:
#         raise Exception(f"Ошибка JSON: {e}") from e