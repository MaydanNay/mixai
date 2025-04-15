import logging
import asyncio

from src.modules.connections.crm.pasiflora.pasiflora_token import PasifloraToken
from src.modules.connections.crm.pasiflora.fetch_pasiflora import fetch_pasiflora
from src.modules.connections.crm.crm_integration import AuthenticationError, CRMIntegration

class PasifloraIntegration(CRMIntegration):
    """
    Интеграция для Pasiflora
    """
    async def auth(self, bot_id: str, crm_username: str, crm_password: str):
        auth_pasiflora = PasifloraToken(bot_id, crm_username, crm_password)
        
        # Синхронная проверка логина перед запуском фонового цикла
        login_success = await auth_pasiflora.login()
        if not login_success:
            await auth_pasiflora.close()
            raise AuthenticationError("Неверный логин или пароль")
        
        # Запускаем фоновый цикл обновления токенов
        asyncio.create_task(auth_pasiflora.run_auth_loop())
        logging.info(f"[{bot_id}] Токены обновлены, запускается процесс CRM Pasiflora")
        return {"status": "success", "message": "Authentication successful"}
    
    async def fetch(self, bot_id: str, crm_username: str, crm_password: str):
        try:
            await fetch_pasiflora(bot_id)
            return {"status": "success", "message": "Data fetched successfully"}
        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка в процессе интеграции Pasiflora: {e}")
            return {"status": "error", "message": str(e)}
        
    async def update(self, bot_id: str, crm_username: str, crm_password: str):
        pass

    async def create(self, bot_id: str, crm_username: str, crm_password: str):
        pass












# import logging
# import asyncio

# from src.database.db_connection import db_conn
# from src.modules.connections.crm.pasiflora.pasiflora_token import PasifloraToken
# from src.modules.connections.crm.pasiflora.fetch_pasiflora import fetch_pasiflora
# from src.modules.connections.crm.crm_integration import AuthenticationError, CRMIntegration

# # Интеграция для Pasiflora
# class PasifloraIntegration(CRMIntegration):
#     async def auth(self, bot_id: str, crm_username: str, crm_password: str):
#         pool = await db_conn.init_db_pool()
#         try:
#             auth_pasiflora = PasifloraToken(bot_id, crm_username, crm_password)

#             # Синхронная проверка логина перед запуском фонового цикла
#             login_success = await auth_pasiflora.login()
#             if not login_success:
#                 await auth_pasiflora.close()
#                 raise AuthenticationError("Неверный логин или пароль для Pasiflora")

#             # Запускаем фоновый цикл обновления токенов
#             asyncio.create_task(auth_pasiflora.run_auth_loop())
#             logging.info(f"[{bot_id}] Токены обновлены, запускается процесс CRM Pasiflora")     
        
#         finally:
#             await pool.close()
#             logging.info(f"[{bot_id}] Пул БД для Pasiflora закрыт")

#     async def fetch(self, bot_id: str, crm_username: str, crm_password: str):
#         try:
#             # Запуск основного процесса извлечения данных из Pasiflora
#             await fetch_pasiflora(bot_id)
#         except Exception as e:
#             logging.error(f"[{bot_id}] Ошибка в процессе интеграции Pasiflora: {e}")

#     async def update(self, bot_id: str, crm_username: str, crm_password: str):
#         pass

#     async def create(self, bot_id: str, crm_username: str, crm_password: str):
#         pass