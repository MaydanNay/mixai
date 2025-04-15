# from typing import Any, Dict, Union

# from src.database.db_connection import db_conn
# from src.modules.connections.crm.cache.db_cache import CachePasiflora

# def convert_all_to_string(data: Any) -> Any:
#     """
#     Рекурсивно преобразует все ключи и значения в строку.
#     """
#     if isinstance(data, dict):
#         return {str(key): convert_all_to_string(value) for key, value in data.items()}
#     elif isinstance(data, list):
#         return [convert_all_to_string(item) for item in data]
#     return str(data)

# class GetCache(CachePasiflora):
#     def __init__(self) -> None:
#         self.spec_cache: Dict[str, Any] = {}
#         self.bouquet_cache: Dict[str, Any] = {}
#         self.categories_cache: Dict[str, Any] = {}
#         self.catalog_cache: Dict[str, Any] = {}
#         self.customer_cache: Dict[str, Any] = {}
#         self.orders_cache: Dict[str, Any] = {}


#     async def get_items(self, category: str) -> Dict[str, Union[dict, str]]:
#         """
#         Получаем кэш дополнительных товаров
#         """
#         pool = await db_conn.init_db_pool()
#         if not category:
#             return {"error": "Параметр 'category' не может быть пустым."}
        
#         VALID_CATEGORIES = {"Игрушки", "Сладости", "Услуги", "Упаковка"}
#         if category not in VALID_CATEGORIES:
#             return {"error": f"Недопустимая категория. Допустимые категории: {', '.join(VALID_CATEGORIES)}."}
        
#         catalog_result = await self.items_catalog_update_cache(pool)
#         if not catalog_result:
#             return {"error": "Товар не найден: кэш каталога товаров пуст."}
        
#         filtered_items = {
#             key: item for key, item in catalog_result.items()
#             if item.get("Категория") == category and int(item.get("Количество", 0)) > 0
#         }
#         return convert_all_to_string(filtered_items)


#     async def get_specifications(self) -> Dict[str, Any]:
#         """
#         Получаем кэш всех букетов
#         """
#         if self.spec_cache:
#             return convert_all_to_string(self.spec_cache)
#         return {"error": "Кэш ассортимента букетов пуст."}


#     async def get_showcase(self) -> Dict[str, Any]:
#         """
#         Получаем кэш букетов из витрины
#         """
#         if self.bouquet_cache:
#             return convert_all_to_string(self.bouquet_cache)
#         return {"error": "Кэш витрины пуст."}


#     async def get_categories_cache(self) -> Dict[str, Any]:
#         """
#         Получаем кэш всех категорий товаров
#         """
#         if self.categories_cache:
#             return convert_all_to_string(self.categories_cache)
#         return {"error": "Кэш категорий товаров пуст."}


#     async def get_customers_cache(self) -> Dict[str, Any]:
#         """
#         Получаем кэш всех клиентов
#         """
#         if self.customer_cache:
#             return convert_all_to_string(self.customer_cache)
#         return {"error": "Кэш клиентов пуст."}


#     async def get_orders_cache(self) -> Dict[str, Any]:
#         """
#         Получаем кэш всех заказов
#         """
#         if self.orders_cache:
#             return convert_all_to_string(self.orders_cache)
#         return {"error": "Кэш заказов пуст."}
    
# # Инициализация экземпляра класса
# get_cache = GetCache()