import asyncio
import logging
import database.db_utils as db_utils

from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.bouquets.bouquets_showcase import init_bouquets_showcase
from AI_pasiflora_specialist.bouquets.bouquets_recipes import init_bouquets_recipes
from AI_pasiflora_specialist.customers.customers_list import init_customers_sync
from AI_pasiflora_specialist.orders.order_list import init_order_list
from AI_pasiflora_specialist.categories.items_catalog import init_catalog_instance
from AI_pasiflora_specialist.categories.categories import init_categories_instance
from AI_pasiflora_specialist.bouquets.bouquets_composition import init_bouquets_composition

# Обёртка для выполнения корутины с перезапуском при возникновении исключения
async def run_with_restart(coro_func, task_name: str, loop_task: bool = True):
    while True:
        try:
            result = await coro_func()
            if not loop_task:
                return result
        except Exception as e:
            logging.exception(f"Ошибка в задаче {task_name}: {e}. Перезапуск через 9 секунд.")
            await asyncio.sleep(9)

# Запускает все асинхронные задачи параллельно в едином event loop
async def start_ai_pasiflora_specialist():
    try:
        # Запускаем задачи, которые должны работать параллельно
        pool = await db_utils.init_db_pool()
        logging.info("Пул БД для AI-Pasiflora открыт")

        task_auth = asyncio.create_task(run_with_restart(auth_pasiflora.run_auth_loop, "Auth_Pasiflora"))
        task_showcase = asyncio.create_task(run_with_restart(init_bouquets_showcase, "Bouquets_Showcase", loop_task=False))
        
        # Сначала ожидаем завершения init_bouquets_recipes
        await run_with_restart(init_bouquets_recipes, "Bouquets_Recipes", loop_task=False)
        
        # После завершения init_bouquets_recipes запускаем
        await run_with_restart(init_bouquets_composition, "Bouquets_Compositions", loop_task=False)
        await run_with_restart(init_categories_instance, "Categories", loop_task=False)
        await run_with_restart(init_catalog_instance, "Items_Catalog", loop_task=False)
        
        # Остальные задачи запускаем параллельно
        task_customers = asyncio.create_task(run_with_restart(init_customers_sync, "Customers", loop_task=False))
        task_orders = asyncio.create_task(run_with_restart(init_order_list, "Orders", loop_task=False))
        
        # Ждём выполнения всех задач (если они завершаются, иначе они будут перезапускаться)
        await asyncio.gather(task_auth, task_showcase, task_customers, task_orders)

    finally:
        if pool is not None:
            await pool.close()
            logging.info("Пул БД для AI-Pasiflora закрыт")