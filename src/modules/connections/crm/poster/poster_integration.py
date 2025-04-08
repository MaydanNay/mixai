import logging
import asyncio

from src.modules.connections.crm.crm_integration import CRMIntegration

# Интеграция для Poster
class PosterIntegration(CRMIntegration):
    async def start(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        logging.info(f"[{bot_name}] Интеграция с Poster пока не реализована.")
        await asyncio.sleep(0)

    async def update(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        logging.info(f"[{bot_name}] Интеграция с Poster пока не реализована.")
        await asyncio.sleep(0)

    async def create(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        logging.info(f"[{bot_name}] Интеграция с Poster пока не реализована.")
        await asyncio.sleep(0)