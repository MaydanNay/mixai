import logging
import asyncio

from src.database.db_connection import db_conn
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.pasiflora import pasiflora
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.APIs.pasiflora_token import PasifloraToken

async def AI_CRM_specialist(bot_id: str, bot_name: str, crm: str, crm_username: str, crm_password: str):
    """
    Запускает AI_CRM_specialist для конкретного бота.
    """
    pool = await db_conn.init_db_pool()
    try:
        if crm == "Pasiflora":
            # Авторизируем аккаунт для создания сессии и токена
            auth_pasiflora = PasifloraToken(bot_id, crm_username, crm_password)
            asyncio.create_task(auth_pasiflora.run_auth_loop())
            logging.info(f"Токены обновлены, запуск CRM процесса для бота {bot_name}")

            # Запускаем работу CRM Pasiflora
            await pasiflora(bot_id)

        elif crm == "Poster":
            logging.info(f"Poster пока не реализован")
            
        else:
            logging.info(f"CRM не требуется для бота {bot_name}")
    except Exception as e:
        logging.error(f"Ошибка в AI_CRM_specialist для {bot_id}: {e}")

    finally:
        await pool.close()
        logging.info("Пул БД закрыт")