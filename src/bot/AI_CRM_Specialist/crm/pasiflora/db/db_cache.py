import re 
import json
import asyncio
import logging
from typing import Any, Dict, Union, List

# Задержка между попытками в секундах
RETRY_DELAY = 60

def convert_all_to_string(data: Any) -> Any:
    """ 
    Рекурсивно преобразует все ключи и значения в строку. 
    """
    if isinstance(data, dict):
        return {str(key): convert_all_to_string(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [convert_all_to_string(item) for item in data]
    else:
        return str(data)

# Класс для управления кэшированием данных Pasiflora из БД
class CachePasiflora:
    def __init__(self) -> None:
        self.spec_cache: Dict[str, Any] = {}
        self.bouquet_cache: Dict[str, Any] = {}
        self.categories_cache: Dict[str, Any] = {}
        self.catalog_cache: Dict[str, Any] = {}
        self.customer_cache: Dict[str, Any] = {}
        self.orders_cache: Dict[str, Any] = {}

    async def bouquets_recipes_update_cache(self, pool) -> Dict[str, Any]:
        while True:
            try:
                async with pool.acquire() as connection:
                    rows = await connection.fetch("""
                        SELECT id, resource_type, title, description, status, created_at, updated_at, public,
                               max_price, min_price, have_invalid_variant_price, video_url, revision,
                               category_id, images_ids, images_urls, created_by, tags,
                               specvariants_id, specvariants_type, included_variant_type, included_variant_id, included_variant_title, included_compositions, included_price
                        FROM pasiflora.specifications
                    """)
                    if not rows:
                        logging.warning("Нет данных в таблице specifications, повторная попытка через 60 секунд.")
                        await asyncio.sleep(RETRY_DELAY)
                        continue

                    bouquets: Dict[Any, Dict[str, Any]] = {}
                    for row in rows:
                        bouquet_id = row["id"]
                        if bouquet_id not in bouquets:
                            image_value = row["images_urls"]
                            if isinstance(image_value, list):
                                image_value = ", ".join(image_value)
                            bouquets[bouquet_id] = {
                                "Название": row["title"],
                                "ID": bouquet_id,
                                "Тип": row["resource_type"],
                                "Описание": row["description"],
                                "Минимальная цена": row["min_price"],
                                "Максимальная цена": row["max_price"],
                                "Наличие невалидной цены": row["have_invalid_variant_price"],
                                "Категория": row["category_id"],
                                "Изображение": image_value,
                                "Варианты букета": []
                            }
                        
                        variant_title = row["included_variant_title"]

                        # Обработка состава букета
                        included_compositions = row["included_compositions"]
                        if isinstance(included_compositions, str):
                            try:
                                included_compositions = json.loads(included_compositions)
                            except json.JSONDecodeError as e:
                                logging.error(f"Ошибка JSON для included_compositions: {e}")
                                included_compositions = []
                        title_qty_items: List[str] = []
                        for composition in included_compositions:
                            title_item = composition.get("title")
                            qty_item = composition.get("qty")
                            title_qty_items.append(f"{title_item} - {qty_item} шт.")
                        all_title_qty = "\n".join([f"- {item}" for item in title_qty_items])

                        # Обработка цены варианта букета
                        included_price = row["included_price"]
                        if isinstance(included_price, str):
                            try:
                                included_price = json.loads(included_price)
                            except json.JSONDecodeError as e:
                                logging.error(f"Ошибка JSON для included_price: {e}")
                                included_price = []
                        price_value = None
                        if included_price:
                            first_price_obj = included_price[0]
                            variant_prices = first_price_obj.get("prices", [])
                            if variant_prices:
                                price_value = variant_prices[0].get("priceValue")

                        if variant_title or title_qty_items:
                            bouquets[bouquet_id]["Варианты букета"].append({
                                "Название варианта букета": variant_title,
                                "Состав букета": all_title_qty,
                                "Стоимость варианта букета": f"{price_value} тенге" if price_value else "N/A"
                            })
                    new_cache: Dict[str, Any] = {}
                    for idx, bouquet in enumerate(bouquets.values(), start=1):
                        key = f"{idx}.{bouquet['Название']}"
                        new_cache[key] = bouquet

                    self.spec_cache = new_cache
                    return self.spec_cache
            except Exception as e:
                logging.exception(f"Ошибка при обновлении кэша specifications: {e}. Повторная попытка через 60 секунд.")
                await asyncio.sleep(RETRY_DELAY)

    async def bouquets_showcase_update_cache(self, pool) -> Dict[str, Any]:
        while True:
            try:
                async with pool.acquire() as connection:
                    rows = await connection.fetch("""
                        SELECT id, title, bouquet_type, description, qty, sale_amount, images_urls
                        FROM pasiflora.bouquets_showcase
                    """)
                    if not rows:
                        logging.warning("Нет данных в таблице bouquets_showcase, повторная попытка через 60 секунд.")
                        await asyncio.sleep(RETRY_DELAY)
                        continue

                    new_cache: Dict[str, Any] = {}
                    for row in rows:
                        title = row["title"]
                        match = re.match(r"^(.*?)\s*\((.*?)\)\s*$", title)
                        if match:
                            base_title = match.group(1).strip()
                            variant_title = match.group(2).strip()
                        else:
                            base_title = title
                            variant_title = None
                        image_value = row["images_urls"]
                        if isinstance(image_value, list):
                            image_value = ", ".join(image_value)

                        new_cache[title] = {
                            "Готовые букеты на витрине": base_title,
                            "Вариант букета": variant_title,
                            "Тип": row["bouquet_type"],
                            "ID": row["id"],
                            "Описание": row["description"],
                            "Количество": row["qty"],
                            "Стоимость": row["sale_amount"],
                            "Изображение": image_value
                        }
                    self.bouquet_cache = new_cache
                    return self.bouquet_cache
            except Exception as e:
                logging.exception(f"Ошибка при обновлении кэша bouquets_showcase: {e}. Повторная попытка через 60 секунд.")
                await asyncio.sleep(RETRY_DELAY)

    async def categories_update_cache(self, pool) -> Dict[str, Any]:
        while True:
            try:
                async with pool.acquire() as connection:
                    rows = await connection.fetch("""
                        SELECT id, type, title, status, deleted
                        FROM pasiflora.categories
                    """)
                    if not rows:
                        logging.warning("Нет данных в таблице categories, повторная попытка через 60 секунд.")
                        await asyncio.sleep(RETRY_DELAY)
                        continue

                    new_cache = {
                        row["title"]: {
                            "Название категории": row["title"],
                            "Тип": row["type"],
                            "ID": row["id"],
                            "Статус": row["status"],
                            "Удалён": row["deleted"],
                        }
                        for row in rows
                    }
                    self.categories_cache = new_cache
                    return self.categories_cache
            except Exception as e:
                logging.exception(f"Ошибка при обновлении кэша categories: {e}. Повторная попытка через 60 секунд.")
                await asyncio.sleep(RETRY_DELAY)

    async def items_catalog_update_cache(self, pool) -> Dict[str, Any]:
        while True:
            try:
                async with pool.acquire() as connection:
                    rows = await connection.fetch("""
                        SELECT category_title, id, title, active_points, min_price, max_price, images_urls
                        FROM pasiflora.items_catalog
                    """)
                    if not rows:
                        logging.warning("Нет данных в таблице items_catalog, повторная попытка через 60 секунд.")
                        await asyncio.sleep(RETRY_DELAY)
                        continue

                    new_cache: Dict[str, Any] = {}
                    for row in rows:
                        if row["active_points"] <= 0:
                            continue
                        images_urls = row["images_urls"]
                        if isinstance(images_urls, list):
                            images_urls = ", ".join(images_urls)
                        new_cache[row["title"]] = {
                            "Категория": row["category_title"],
                            "Название": row["title"],
                            "ID": row["id"],
                            "Количество": row["active_points"],
                            "Минимальная цена": row["min_price"],
                            "Максимальная цена": row["max_price"],
                            "URL изображений": images_urls
                        }
                    self.catalog_cache = new_cache
                    return self.catalog_cache
            except Exception as e:
                logging.exception(f"Ошибка при обновлении кэша items_catalog: {e}. Повторная попытка через 60 секунд.")
                await asyncio.sleep(RETRY_DELAY)

    async def customers_update_cache(self, pool) -> Dict[str, Any]:
        while True:
            try:
                async with pool.acquire() as conn:
                    rows = await conn.fetch("""
                        SELECT id, title, gender, phone, instagram, current_points 
                        FROM pasiflora.customers
                    """)
                    if not rows:
                        logging.warning("Нет данных в таблице customers, повторная попытка через 60 секунд.")
                        await asyncio.sleep(RETRY_DELAY)
                        continue

                    new_cache: Dict[str, Any] = {}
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
                        if phone in new_cache:
                            if isinstance(new_cache[phone], list):
                                new_cache[phone].append(customer_data)
                            else:
                                new_cache[phone] = [new_cache[phone], customer_data]
                        else:
                            new_cache[phone] = customer_data
                    self.customer_cache = new_cache
                    return self.customer_cache
            except Exception as e:
                logging.exception(f"Ошибка при обновлении кэша customers: {e}. Повторная попытка через 60 секунд.")
                await asyncio.sleep(RETRY_DELAY)

    async def orders_update_cache(self, pool) -> Dict[Any, Any]:
        while True:
            try:
                async with pool.acquire() as connection:
                    rows = await connection.fetch("""
                        SELECT id, order_type, status, order_date, doc_no, description, budget, due_time,
                               delivery, delivery_comments, delivery_city, delivery_street, delivery_house,
                               delivery_apartment, delivery_building, delivery_time_from, delivery_time_to,
                               delivery_contact, delivery_phone_number, created_at, updated_at, updated_status_at,
                               modified_at, fiscal, fiscalized, by_bonuses, posted, posted_at, cancel_comment,
                               total_amount, payments_amount, is_external, external_id, delivery_status,
                               fiscalized_at, revision, amo_lead_id, delivery_phone_code, source_id, store_id,
                               customer_id, posted_by_id, created_by_id, locked_by_id, pending_payments, self_link
                        FROM pasiflora.orders
                    """)
                    if not rows:
                        logging.warning("Нет данных в таблице orders, повторная попытка через 60 секунд.")
                        await asyncio.sleep(RETRY_DELAY)
                        continue

                    new_cache = {row["id"]: dict(row) for row in rows}
                    self.orders_cache = new_cache
                    return self.orders_cache
            except Exception as e:
                logging.exception(f"Ошибка при обновлении кэша orders_list: {e}. Повторная попытка через 60 секунд.")
                await asyncio.sleep(RETRY_DELAY)

    async def get_items_catalog(self, pool, category: str) -> Dict[str, Union[dict, str]]:
        if not category:
            return {"error": "Параметр 'category' не может быть пустым."}
        
        VALID_CATEGORIES = {"Игрушки", "Сладости", "Услуги", "Упаковка"}

        category = str(category)
        if category not in VALID_CATEGORIES:
            return {"error": f"Недопустимая категория. Допустимые категории: {', '.join(self.VALID_CATEGORIES)}."}

        catalog_result = await self.items_catalog_update_cache(pool)
        if not catalog_result:
            return {"error": "Товар не найден: кэш каталога товаров пуст."}

        filtered_items = {
            key: item for key, item in catalog_result.items()
            if item.get("Категория") == category and int(item.get("Количество", 0)) > 0
        }
        return convert_all_to_string(filtered_items)

    async def get_spec_cache(self) -> Dict[str, Any]:
        if self.spec_cache:
            return convert_all_to_string(self.spec_cache)
        return {"error": "Кэш ассортимента букетов пуст."}

    async def get_bouquet_cache(self) -> Dict[str, Any]:
        if self.bouquet_cache:
            return convert_all_to_string(self.bouquet_cache)
        return {"error": "Кэш витрины пуст."}

    async def get_categories_cache(self) -> Dict[str, Any]:
        if self.categories_cache:
            return convert_all_to_string(self.categories_cache)
        return {"error": "Кэш категорий товаров пуст."}

    async def get_customers_cache(self) -> Dict[str, Any]:
        if self.customer_cache:
            return convert_all_to_string(self.customer_cache)
        return {"error": "Кэш клиентов пуст."}

    async def get_orders_cache(self) -> Dict[str, Any]:
        if self.orders_cache:
            return convert_all_to_string(self.orders_cache)
        return {"error": "Кэш заказов пуст."}

    async def update_all_caches(self, pool) -> None:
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
            await self.update_all_caches(pool)
            await asyncio.sleep(RETRY_DELAY)

# Создаем экземпляр класса
cache_pasiflora = CachePasiflora()