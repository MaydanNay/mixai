import os
import logging
from pathlib import Path
from typing import AsyncGenerator, Union

from src.a2a.types import (
    Message,
    TextPart,
    A2AClientHTTPError,
    A2AClientJSONError,
    AgentCard,
)
from src.a2a.client import A2AClient
from src.a2a.client.card_resolver import A2ACardResolver


def create_client(agent_reference: Union[AgentCard, str]) -> A2AClient:
    """Создаёт и возвращает A2AClient, корректно обрабатывая путь к JSON-файлу,
    URL сервера агента или уже загруженный объект AgentCard.
    """
    # Путь к локальному файлу agent.json
    if isinstance(agent_reference, str) and os.path.isfile(agent_reference):
        raw = Path(agent_reference).read_text(encoding="utf-8")
        agent_card = AgentCard.model_validate_json(raw)

    # URL базового адреса агента
    elif isinstance(agent_reference, str):
        base_url = agent_reference.rstrip('/')
        resolver = A2ACardResolver(base_url)
        agent_card = resolver.get_agent_card()

    # Уже готовый объект AgentCard
    elif isinstance(agent_reference, AgentCard):
        agent_card = agent_reference

    else:
        raise ValueError(
            "Некорректный agent_reference: ожидается путь к файлу, URL или AgentCard"
        )

    # Создаём клиента, передавая готовую карточку
    return A2AClient(agent_card=agent_card)


# async def call_agent(agent_b_card: Union[AgentCard, str], message: str, session_id: str, task_id: str
# ) -> AsyncGenerator[str, None]:
#     """Посылает задачу агенту и возвращает финальный ответ по SSE-стриму.
#     Вместо URL принимает либо уже распарсенный AgentCard, либо путь к файлу JSON.
#     """
#     client = create_client(agent_b_card)

#     params_dict = {
#         "id": task_id,
#         "sessionId": session_id,
#         "message": Message(role="user", parts=[TextPart(text=message)]),
#         "acceptedOutputModes": ["text/plain"],
#     }
#     logging.info(f"Параметры для TaskSendParams: {params_dict}")
    
#     try:
#         async for event in client.send_task_streaming(params_dict):
#             if event.result and event.result.message:
#                 part = event.result.message.parts[0]
#                 if isinstance(part, TextPart):
#                     yield part.text
#     except A2AClientHTTPError as e:
#         raise RuntimeError(f"HTTP error in A2AClient: {e}") from e
#     except A2AClientJSONError as e:
#         raise RuntimeError(f"JSON error in A2AClient: {e}") from e

async def call_agent(agent_b_card: Union[AgentCard, str], message: str, session_id: str, task_id: str) -> str:
    client = create_client(agent_b_card)
    params_dict = {
        "id": task_id,
        "sessionId": session_id,
        "message": Message(role="user", parts=[TextPart(text=message)]),
        "acceptedOutputModes": ["text/plain"],
    }
    logging.info(f"Параметры для TaskSendParams: {params_dict}")
    try:
        response = await client.send_task(params_dict)
        if response.result and response.result.message:
            part = response.result.message.parts[0]
            if isinstance(part, TextPart):
                return part.text
        return "Нет ответа"
    except A2AClientHTTPError as e:
        raise RuntimeError(f"HTTP error in A2AClient: {e}") from e
    except A2AClientJSONError as e:
        raise RuntimeError(f"JSON error in A2AClient: {e}") from e