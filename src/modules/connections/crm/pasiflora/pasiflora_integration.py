import logging
import asyncio

from src.database.db_connection import db_conn
from src.modules.connections.crm.crm_integration import CRMIntegration
from src.modules.connections.crm.pasiflora.fetch_pasiflora import fetch_pasiflora
from src.modules.auth.auth_pasiflora.controllers.pasiflora_token import PasifloraToken

# Интеграция для Pasiflora
class PasifloraIntegration(CRMIntegration):
    async def fetch(self, bot_id: str, crm_username: str, crm_password: str):
        pool = await db_conn.init_db_pool()
        try:
            # Запуск фонового процесса обновления токенов для Pasiflora
            auth_pasiflora = PasifloraToken(bot_id, crm_username, crm_password)
            asyncio.create_task(auth_pasiflora.run_auth_loop())
            logging.info(f"[{bot_id}] Токены обновлены, запускается процесс CRM Pasiflora")
            
            # Запуск основного процесса извлечения данных из Pasiflora
            await fetch_pasiflora(bot_id)
        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка в процессе интеграции Pasiflora: {e}")
        finally:
            await pool.close()
            logging.info(f"[{bot_id}] Пул БД для Pasiflora закрыт")

    async def update(self, bot_id: str, crm_username: str, crm_password: str):
        """
        Запускает процесс работы с CRM для конкретного AI-бота.
        """
        pass

    async def create(self, bot_id: str, crm_username: str, crm_password: str):
        """
        Запускает процесс работы с CRM для конкретного AI-бота.
        """
        pass