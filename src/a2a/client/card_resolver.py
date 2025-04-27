# import json
# import httpx
# import logging
# from src.a2a.types import AgentCard, A2AClientJSONError

# class A2ACardResolver:
#     def __init__(self, base_url, agent_card_path="/.well-known/agent.json"):
#         self.base_url = base_url.rstrip("/")
#         self.agent_card_path = agent_card_path.lstrip("/")

#     def get_agent_card(self) -> AgentCard:
#         url = self.base_url + "/" + self.agent_card_path
#         logging.info(f"Попытка загрузить agent.json по URL: {url}")
#         with httpx.Client(timeout=120.0, verify=False) as client:
#             try:
#                 response = client.get(url)
#                 logging.info(f"Статус ответа: {response.status_code}")
#                 response.raise_for_status()
#                 return AgentCard(**response.json())
#             except httpx.HTTPStatusError as e:
#                 logging.error(f"HTTP ошибка: {e}")
#                 raise
#             except json.JSONDecodeError as e:
#                 logging.error(f"Ошибка декодирования JSON: {e}")
#                 raise A2AClientJSONError(str(e)) from e
            
import json
import httpx
import logging
from src.a2a.types import AgentCard, A2AClientJSONError

class A2ACardResolver:
    def __init__(self, base_url, agent_card_path="/.well-known/agent.json"):
        self.base_url = base_url.rstrip("/")
        self.agent_card_path = agent_card_path.lstrip("/")

    async def get_agent_card(self) -> AgentCard:
        url = self.base_url + "/" + self.agent_card_path
        logging.info(f"Попытка загрузить agent.json по URL: {url}")
        async with httpx.AsyncClient(timeout=60.0, verify=False) as client:
            try:
                response = await client.get(url)
                logging.info(f"Статус ответа: {response.status_code}")
                response.raise_for_status()
                return AgentCard(**response.json())
            except httpx.HTTPStatusError as e:
                logging.error(f"HTTP ошибка: {e}")
                raise
            except json.JSONDecodeError as e:
                logging.error(f"Ошибка декодирования JSON: {e}")
                raise A2AClientJSONError(str(e)) from e