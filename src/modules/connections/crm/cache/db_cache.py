import re
import json
import asyncio
import logging
from typing import Any, Dict, Union, List, Callable

from src.database.db_connection import db_conn

RETRY_DELAY = 60

# def convert_all_to_string(data: Any) -> Any:
#     """
#     Рекурсивно преобразует все ключи и значения в строку.
#     """
#     if isinstance(data, dict):
#         return {str(key): convert_all_to_string(value) for key, value in data.items()}
#     elif isinstance(data, list):
#         return [convert_all_to_string(item) for item in data]
#     return str(data)

def safe_json_loads(value: Any) -> Any:
    """
    Пытается выполнить json.loads, если value – строка, иначе возвращает value
    """
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError as e:
            logging.error(f"Ошибка JSON: {e}")
            return []
    return value

def join_images(image_value: Any) -> str:
    """
    Преобразует список изображений в строку через запятую, если это список
    """
    if isinstance(image_value, list):
        return ", ".join(image_value)
    return image_value

async def fetch_with_retry(pool, query: str, process_rows: Callable[[List[Dict[str, Any]]], Any], error_context: str) -> Any:
    """
    Общая функция для выборки данных из БД с повторными попытками
    """
    while True:
        try:
            async with pool.acquire() as connection:
                rows = await connection.fetch(query)
                if not rows:
                    logging.warning(f"Нет данных ({error_context}), повторная попытка через {RETRY_DELAY} секунд.")
                    await asyncio.sleep(RETRY_DELAY)
                    continue
                processed = process_rows(rows)
                # logging.debug(f"Обработанные данные ({error_context}): {processed}")
                return processed
        except Exception as e:
            logging.exception(f"Ошибка при обновлении кэша {error_context}: {e}. Повторная попытка через {RETRY_DELAY} секунд.")
            await asyncio.sleep(RETRY_DELAY)

class CachePasiflora:
    def __init__(self) -> None:
        self.spec_cache: Dict[str, Any] = {}
        self.bouquet_cache: Dict[str, Any] = {}
        self.categories_cache: Dict[str, Any] = {}
        self.catalog_cache: Dict[str, Any] = {}
        self.customer_cache: Dict[str, Any] = {}
        self.orders_cache: Dict[str, Any] = {}

    async def bouquets_recipes_update_cache(self, pool) -> Dict[str, Any]:
        query = """
            SELECT id, resource_type, title, description, status, created_at, updated_at, public,
                   max_price, min_price, have_invalid_variant_price, video_url, revision,
                   category_id, images_ids, images_urls, created_by, tags, specvariants_id, specvariants_type, 
                   included_variant_type, included_variant_id, included_variant_title, included_compositions, included_price
            FROM pasiflora.specifications
        """
        def process(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            bouquets = {}
            for row in rows:
                bouquet_id = row["id"]
                bouquet_title = row["title"]
                if bouquet_id not in bouquets:
                    bouquets[bouquet_title] = {
                        "bouquet_type": row["resource_type"],
                        "bouquet_title": bouquet_title,
                        "bouquet_id": bouquet_id,
                        "Описание": row["description"],
                        "Минимальная цена": row["min_price"],
                        "Максимальная цена": row["max_price"],
                        "Наличие невалидной цены": row["have_invalid_variant_price"],
                        "Категория": row["category_id"],
                        "Изображение": join_images(row["images_urls"]),
                        "Варианты букета": []
                    }
                variant_title = row["included_variant_title"]

                # Обработка состава букета
                compositions = safe_json_loads(row["included_compositions"]) or []
                title_qty_items = [
                    f"{comp.get('title')} - {comp.get('qty')} шт." for comp in compositions if isinstance(comp, dict)
                ]
                all_title_qty = "\n".join(f"- {item}" for item in title_qty_items)

                # Обработка цены варианта букета
                included_price = safe_json_loads(row["included_price"])
                price_value = None
                if included_price and isinstance(included_price, list):
                    first_price_obj = included_price[0]
                    variant_prices = first_price_obj.get("prices", [])
                    if variant_prices and isinstance(variant_prices, list):
                        price_value = variant_prices[0].get("priceValue")
                
                if variant_title or title_qty_items:
                    bouquets[bouquet_title]["Варианты букета"].append({
                        "Название варианта букета": variant_title,
                        "Состав букета": all_title_qty,
                        "Стоимость варианта букета": f"{price_value} ₸" if price_value else "N/A"
                    })
            return {f"{idx}.{b['bouquet_title']}": b for idx, b in enumerate(bouquets.values(), start=1)}
        
        self.spec_cache = await fetch_with_retry(pool, query, process, "specifications")
        # logging.info(f"{json.dumps (self.spec_cache, indent=2, ensure_ascii=False, default=str)}")

        return self.spec_cache

    # async def bouquets_showcase_update_cache(self, pool) -> List[Dict[str, Any]]:
    #     query = """
    #         SELECT bouquet_id, bouquet_title, bouquet_type,
    #                bouquet_description, bouquet_qty, bouquet_sale_amount,
    #                images_urls, included_compositions
    #         FROM pasiflora.bouquets_showcase
    #     """
    #     def process(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    #         result = []
    #         for row in rows:
    #             compositions = safe_json_loads(row["included_compositions"]) or []
    #             formatted = []
    #             for comp in compositions:
    #                 line = f"{comp.get('title','Неизвестно')} - {comp.get('qty',0)} шт."
    #                 if comp.get("price"):
    #                     line += f", Цена: {comp['price']} ₸"
    #                 if comp.get("amount"):
    #                     line += f", Сумма: {comp['amount']} ₸"
    #                 formatted.append(line)

    #             result.append({
    #                 "bouquet_id":           row["bouquet_id"],
    #                 "bouquet_title":         row["bouquet_title"],
    #                 "bouquet_type":         row["bouquet_type"],
    #                 "bouquet_description":  row["bouquet_description"],
    #                 "bouquet_qty":          row["bouquet_qty"],
    #                 "bouquet_sale_amount":        row["bouquet_sale_amount"],
    #                 "images_urls":       join_images(row["images_urls"]),
    #                 "bouquet_compositions": formatted
    #             })
    #         self.bouquet_cache = result
    #         return result

    #     self.bouquet_cache = await fetch_with_retry(
    #         pool, query, process, "bouquets_showcase"
    #     )
    #     return self.bouquet_cache





    async def bouquets_showcase_update_cache(self, pool) -> Dict[str, Any]:
        query = """
            SELECT bouquet_id, bouquet_title, bouquet_type, bouquet_description, bouquet_qty, bouquet_sale_amount, images_urls, included_compositions
            FROM pasiflora.bouquets_showcase
        """
        def process(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            cache = {}
            for row in rows:
                bouquet_title = row["bouquet_title"]
                
                # Обработка состава букета
                compositions = safe_json_loads(row["included_compositions"]) or []
                formatted_compositions = []
                for comp in compositions:
                    comp_title = comp.get("title", "Неизвестно")
                    comp_qty = comp.get("qty", 0)
                    comp_price = comp.get("price")
                    comp_amount = comp.get("amount")

                    line = f"{comp_title} - {comp_qty} шт."
                    if comp_price:
                        line += f", Цена: {comp_price} ₸"
                    if comp_amount:
                        line += f", Сумма: {comp_amount} ₸"

                    formatted_compositions.append(line)

                cache[bouquet_title] = {
                    "bouquet_type": row["bouquet_type"],
                    "bouquet_id": row["bouquet_id"],
                    "Описание": row["bouquet_description"],
                    "Количество": row["bouquet_qty"],
                    "Стоимость": row["bouquet_sale_amount"],
                    "Изображение": join_images(row["images_urls"]),
                    "Состав букета": formatted_compositions
                }

            self.bouquet_cache = cache
            return self.bouquet_cache
        
        self.bouquet_cache = await fetch_with_retry(pool, query, process, "bouquets_showcase")
        # logging.info(f"bouquet_cache: {json.dumps(self.bouquet_cache, indent=2, ensure_ascii=False, default=str)}")
        return self.bouquet_cache

    async def categories_update_cache(self, pool) -> Dict[str, Any]:
        query = """
            SELECT id, type, title, status, deleted
            FROM pasiflora.categories
        """
        def process(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            cache = {}
            for row in rows:
                title = row["title"]
                cache[title] = {
                        "Название категории": title,
                        "Тип": row["type"],
                        "ID": row["id"],
                        "Статус": row["status"],
                        "Удалён": row["deleted"],
                    }
            self.categories_cache = cache
            return self.categories_cache
        self.categories_cache = await fetch_with_retry(pool, query, process, "categories")
        # logging.info(f"categories: {json.dumps(self.categories_cache, indent=2, ensure_ascii=False, default=str)}")
        
        return self.categories_cache


    async def items_catalog_update_cache(self, pool) -> Dict[str, Any]:
        query = """
            SELECT category_title, id, title, active_points, min_price, max_price, images_urls
            FROM pasiflora.items_catalog
        """
        def process(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            cache = {}
            for row in rows:
                if row["active_points"] <= 0:
                    continue
                cache[row["title"]] = {
                    "Категория": row["category_title"],
                    "Название": row["title"],
                    "ID": row["id"],
                    "Количество": row["active_points"],
                    "Минимальная цена": row["min_price"],
                    "Максимальная цена": row["max_price"],
                    "URL изображений": join_images(row["images_urls"])
                }
            self.catalog_cache = cache
            return self.catalog_cache
        self.catalog_cache = await fetch_with_retry(pool, query, process, "items_catalog")
        # logging.info(f"items_catalog: {json.dumps(self.catalog_cache, indent=2, ensure_ascii=False, default=str)}")
        
        return self.catalog_cache


    async def customers_update_cache(self, pool) -> Dict[str, Any]:
        query = """
            SELECT id, title, gender, phone, instagram, current_points 
            FROM pasiflora.customers
        """
        def process(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            cache = {}
            for row in rows:
                phone = str(row["phone"])
                customer_data = {
                    "ID": row["id"],
                    "Имя": row["title"],
                    "Пол": row["gender"],
                    "Номер телефона": phone,
                    "Instagram": row["instagram"],
                    "Количество доступных бонусов": row["current_points"],
                }
                if phone in cache:
                    if isinstance(cache[phone], list):
                        cache[phone].append(customer_data)
                    else:
                        cache[phone] = [cache[phone], customer_data]
                else:
                    cache[phone] = customer_data
            self.customer_cache = cache
            return self.customer_cache
        self.customer_cache = await fetch_with_retry(pool, query, process, "customers")

        return self.customer_cache


    async def orders_update_cache(self, pool) -> Dict[Any, Any]:
        query = """
            SELECT id, order_type, status, order_date, doc_no, description, budget, due_time,
                   delivery, delivery_comments, delivery_city, delivery_street, delivery_house,
                   delivery_apartment, delivery_building, delivery_time_from, delivery_time_to,
                   delivery_contact, delivery_phone_number, created_at, updated_at, updated_status_at,
                   modified_at, fiscal, fiscalized, by_bonuses, posted, posted_at, cancel_comment,
                   total_amount, payments_amount, is_external, external_id, delivery_status,
                   fiscalized_at, revision, amo_lead_id, delivery_phone_code, source_id, store_id,
                   customer_id, posted_by_id, created_by_id, locked_by_id, pending_payments, self_link
            FROM pasiflora.orders
        """
        def process(rows: List[Dict[str, Any]]) -> Dict[Any, Any]:
            return {row["id"]: dict(row) for row in rows}

        self.orders_cache = await fetch_with_retry(pool, query, process, "orders")
        return self.orders_cache


    async def update_all_caches(self, bot_id, pool) -> None:
        await asyncio.gather(
            self.bouquets_recipes_update_cache(pool),
            self.bouquets_showcase_update_cache(pool),
            self.categories_update_cache(pool),
            self.items_catalog_update_cache(pool),
            self.customers_update_cache(pool),
            self.orders_update_cache(pool)
        )

    async def periodic_update(self, bot_id, pool) -> None:
        while True:
            await self.update_all_caches(bot_id, pool)
            await asyncio.sleep(RETRY_DELAY)





    # async def get_items(self, category: str) -> Dict[str, Union[dict, str]]:
    #     """
    #     Получаем кэш дополнительных товаров
    #     """
    #     pool = await db_conn.init_db_pool()
    #     if not category:
    #         return {"error": "Параметр 'category' не может быть пустым."}
        
    #     VALID_CATEGORIES = {"Игрушки", "Сладости", "Услуги", "Упаковка"}
    #     if category not in VALID_CATEGORIES:
    #         return {"error": f"Недопустимая категория. Допустимые категории: {', '.join(VALID_CATEGORIES)}."}
        
    #     catalog_result = await self.items_catalog_update_cache(pool)
    #     if not catalog_result:
    #         return {"error": "Товар не найден: кэш каталога товаров пуст."}
        
    #     filtered_items = {
    #         key: item for key, item in catalog_result.items()
    #         if item.get("Категория") == category and int(item.get("Количество", 0)) > 0
    #     }
    #     return convert_all_to_string(filtered_items)

    # async def get_specifications(self) -> Dict[str, Any]:
    #     """
    #     Получаем кэш всех букетов
    #     """
    #     if self.spec_cache:
    #         return convert_all_to_string(self.spec_cache)
    #     return {"error": "Кэш ассортимента букетов пуст."}

    # async def get_showcase(self) -> Union[List[Dict[str, Any]], Dict[str, str]]:
    #     """
    #     Получаем кэш букетов из витрины
    #     """
    #     if self.bouquet_cache:
    #         return convert_all_to_string(self.bouquet_cache)
    #     return {"error": "Кэш витрины пуст."}
    
    # async def get_categories_cache(self) -> Dict[str, Any]:
    #     """
    #     Получаем кэш всех категорий товаров
    #     """
    #     if self.categories_cache:
    #         return convert_all_to_string(self.categories_cache)
    #     return {"error": "Кэш категорий товаров пуст."}


    # async def get_customers_cache(self) -> Dict[str, Any]:
    #     """
    #     Получаем кэш всех клиентов
    #     """
    #     if self.customer_cache:
    #         return convert_all_to_string(self.customer_cache)
    #     return {"error": "Кэш клиентов пуст."}


    # async def get_orders_cache(self) -> Dict[str, Any]:
    #     """
    #     Получаем кэш всех заказов
    #     """
    #     if self.orders_cache:
    #         return convert_all_to_string(self.orders_cache)
    #     return {"error": "Кэш заказов пуст."}

# Инициализация экземпляра класса
# cache_pasiflora = CachePasiflora()