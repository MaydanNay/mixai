import asyncio
import logging

from src.database.db_connection import db_conn
from src.modules.connections.crm.pasiflora.database.db_cache import cache_pasiflora

from src.modules.connections.crm.pasiflora.APIs.GET.orders import init_orders
from src.modules.connections.crm.pasiflora.APIs.GET.customers import init_customers
from src.modules.connections.crm.pasiflora.APIs.GET.categories import init_categories
from src.modules.connections.crm.pasiflora.APIs.GET.items_catalog import init_items_catalog
from src.modules.connections.crm.pasiflora.APIs.GET.bouquets_showcase import init_bouquets_showcase
from src.modules.connections.crm.pasiflora.APIs.GET.compositions_showcase import init_showcase_compositions
from src.modules.connections.crm.pasiflora.APIs.GET.bouquets_specifications import init_bouquets_specifications
from src.modules.connections.crm.pasiflora.APIs.GET.compositions_specifications import init_specifications_compositions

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
async def fetch_pasiflora(bot_id):
    pool = await db_conn.init_db_pool()
    try:
        # Сначала ожидаем завершения init_bouquets_recipes
        await run_with_restart(lambda: init_bouquets_specifications(pool, bot_id), "Bouquets_Specifications", loop_task=False)
        
        # После завершения init_bouquets_recipes запускаем
        await run_with_restart(lambda: init_categories(pool, bot_id), "Categories", loop_task=False)
        
        # Остальные задачи запускаем параллельно
        task_bouquets_showcase = asyncio.create_task(run_with_restart(lambda: init_bouquets_showcase(pool, bot_id), "Bouquets_Showcase", loop_task=False))
        task_showcase_compositions = asyncio.create_task(run_with_restart(lambda: init_showcase_compositions(pool, bot_id), "Showcase_Compositions", loop_task=False))
        task_specifications_compositions = asyncio.create_task(run_with_restart(lambda: init_specifications_compositions(pool, bot_id), "Specifications_Compositions", loop_task=False))
        task_items_catalog = asyncio.create_task(run_with_restart(lambda: init_items_catalog(pool, bot_id), "Items_Catalog", loop_task=False))
        task_customers = asyncio.create_task(run_with_restart(lambda: init_customers(pool, bot_id), "Customers", loop_task=False))
        task_orders = asyncio.create_task(run_with_restart(lambda: init_orders(pool, bot_id), "Orders", loop_task=False))
        
        # Ждём выполнения всех задач
        await asyncio.gather(task_bouquets_showcase, task_showcase_compositions, task_specifications_compositions, task_items_catalog, task_customers, task_orders)
        
        await cache_pasiflora.periodic_update(bot_id, pool)
    finally:
        if pool is not None:
            await pool.close()