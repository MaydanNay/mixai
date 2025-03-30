import asyncio
import logging
from src.modules.bot.services.bot_data_service import get_all_bots
from src.modules.bot.AI_Manager.telegram_bot import AI_manager
from src.modules.bot.AI_CRM_Specialist.AI_CRM_Specialist import AI_CRM_specialist

# Глобальный словарь для отслеживания запущенных задач по bot_id
running_tasks = {}

async def poll_new_bots(interval: int = 30):
    """
    Периодически опрашивает таблицу bots.bots и запускает фоновые задачи
    для новых клиентов, которых ещё нет в running_tasks.
    """
    while True:
        try:
            bots = await get_all_bots(refresh=True)
            for bot_id, data in bots.items():
                if bot_id not in running_tasks:
                    bot_name = data.get('bot_name')
                    crm = data.get('crm')
                    crm_username = data.get('crm_username')
                    crm_password = data.get('crm_password')
                    logging.info(f"Обнаружен новый бот: {bot_name} (ID: {bot_id}), CRM: {crm}")
                    
                    # Создаем задачи для AI_manager и AI_CRM_specialist
                    # task_manager = asyncio.create_task(AI_manager(bot_id))
                    # task_crm = asyncio.create_task(AI_CRM_specialist(bot_id, bot_name, crm, crm_username, crm_password))
                    # running_tasks[bot_id] = (task_crm)

                    logging.debug(f"Запущены фоновые задачи для bot_id: {bot_id}")
        except Exception as e:
            logging.error(f"Ошибка при опросе новых ботов: {e}")
        await asyncio.sleep(interval)
