import logging
import asyncio

from src.modules.connections.crm_integration import CRMIntegration

# Интеграция для Poster
class PosterIntegration(CRMIntegration):
    async def start(self, agent_id: str, agent_name: str, crm_username: str, crm_password: str):
        logging.info(f"[{agent_name}] Интеграция с Poster пока не реализована.")
        await asyncio.sleep(0)

    async def update(self, agent_id: str, agent_name: str, crm_username: str, crm_password: str):
        logging.info(f"[{agent_name}] Интеграция с Poster пока не реализована.")
        await asyncio.sleep(0)

    async def create(self, agent_id: str, agent_name: str, crm_username: str, crm_password: str):
        logging.info(f"[{agent_name}] Интеграция с Poster пока не реализована.")
        await asyncio.sleep(0)