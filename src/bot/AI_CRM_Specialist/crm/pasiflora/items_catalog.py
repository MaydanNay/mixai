import asyncio
import asyncpg
import logging
from datetime import datetime

from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db_cache import cache_pasiflora
from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db import items_catalog_update_db
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_synchronizer import PasifloraSynchronizer
from src.bot.AI_CRM_Specialist.crm.pasiflora.utils.download_images_pasiflora import download_images_combined

class ItemsCatalog(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, interval: int, base_url: str, headers: dict) -> None:
        super().__init__(pool, interval, base_url, headers)
        self.remote_ids: list[str] = []

        self.global_image_index = 1
        self.global_index_lock = asyncio.Lock()

    async def fetch_catalog_for_category(self, category_id) -> dict | None:
        filter_params = "include=logo&page[size]=300"
        url = f"{self.base_url}/catalog/{category_id}?{filter_params}"
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logging.error(f"Ошибка {response.status} при получении каталога для категории {category_id}: {text}")
                    return {"data": [], "included": []}
                data = await response.json()
                data.pop("meta", None)
                return {"data": data.get("data", []), "included": data.get("included", [])}
        except Exception as e:
            logging.error(f'Ошибка при выполнении запроса: {e}')
            return None
    
    async def fetch_data(self) -> dict | None:
        # Интегрированная логика получения категорий и их каталогов
        categories_result = await cache_pasiflora.get_categories_cache()
        if "error" in categories_result:
            logging.error(categories_result["error"])
            return []
        
        categories = [{"id": value.get("ID", key), **value} for key, value in categories_result.items()]
        tasks = []
        for category in categories:
            category_id = category["id"]
            tasks.append(self.fetch_catalog_for_category(category_id))
        
        catalogs = await asyncio.gather(*tasks)
        for idx, category in enumerate(categories):
            category["catalog"] = catalogs[idx]
            title = category.get("title") or category.get("Название категории", "Неизвестная категория")
        return categories

    async def process_single_item(self, item, image_mapping, category_id):
        attributes = item.get("attributes", {})
        relationships = item.get("relationships", {})
        category_data = relationships.get("category", {}).get("data", {})
        logo_data = relationships.get("logo", {}).get("data") or {}
        logo_id = logo_data.get("id")
        updated_at_str = attributes.get("updatedAt")
        updated_at = None
        if updated_at_str:
            try:
                updated_at = datetime.fromisoformat(updated_at_str)
                if updated_at.tzinfo is not None:
                    updated_at = updated_at.astimezone().replace(tzinfo=None)
            except Exception as e:
                logging.error(f"Ошибка парсинга updatedAt: {updated_at_str} - {e}")
        
        # images_url_list = await process_images(bouquet_id, title_val, bouquet_type, images_ids, image_files, "bouquets_showcase_images", self.headers)

        # Если имеется изображение, вызываем download_images_combined для его скачивания
        if logo_id and logo_id in image_mapping:
            images_list = [
                (logo_id, item.get("id"), attributes.get("title"), item.get("type"), image_mapping[logo_id])
            ]
            async with self.global_index_lock:
                start_index = self.global_image_index
                self.global_image_index += len(images_list)
            public_urls = await asyncio.to_thread(
                download_images_combined,
                images_list,
                "items_catalog_images",
                self.headers,
                start_index
            )
            logo_public_url = public_urls[0] if public_urls else ""
        else:
            logo_public_url = ""
        
        # Формируем кортеж без данных категории (их добавим далее)
        return (
            item.get("id"),
            item.get("type"),
            attributes.get("itemId"),
            attributes.get("itemType"),
            attributes.get("title"),
            attributes.get("activePoints"),
            attributes.get("minPrice"),
            attributes.get("maxPrice"),
            updated_at,
            attributes.get("public"),
            attributes.get("fractional"),
            attributes.get("revision"),
            attributes.get("deleted"),
            category_data.get("id") or category_id,
            logo_id if logo_id else "",
            logo_public_url
        )

    async def process_data(self, data: dict) -> list:
        all_items = []
        for category in data:
            catalog = category.get("catalog", {})
            data_items = catalog.get("data", [])
            included_items = catalog.get("included", [])
            
            # Формируем словарь для сопоставления изображений
            image_mapping = {}
        
            # Обрабатываем изображения из "included"
            for incl in included_items:
                if incl.get("type") == "images":
                    incl_attr = incl.get("attributes", {})
                    image_mapping[incl.get("id")] = incl_attr.get("file")
            tasks = [self.process_single_item(item, image_mapping, category["id"]) for item in data_items]
            items = await asyncio.gather(*tasks)
            all_items.extend(items)
        self.remote_ids = [item[0] for item in all_items if item[0]]
        
        # Получаем данные категорий из кэша
        raw_categories = await cache_pasiflora.get_categories_cache()

        # Создаем mapping: ключ – ID категории, значение – "Название категории"
        category_mapping = { v["ID"]: v.get("Название категории", "") for v in raw_categories.values() if "ID" in v }
        
        # Для каждого товара добавляем название категории (вставляем на позицию 14)
        new_all_items = []
        for item in all_items:
            cat_id = item[13]
            cat_title = category_mapping.get(cat_id, "")

            # Новая структура: первые 14 полей, затем category_title, затем оставшиеся поля (logo_id, logo_public_url)
            new_item = item[:14] + (cat_title,) + item[14:]
            new_all_items.append(new_item)
        logging.info(f"Данные для items_catalog получены")
        
        return new_all_items

    async def update_db(self, records: list[tuple]) -> None:
        await items_catalog_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "ItemsCatalog":
        auth_data = await pasiflora_connection(bot_id)
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал синхронизации
        interval = 1 * 60
        
        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
items_catalog: ItemsCatalog | None = None
async def init_items_catalog(pool, bot_id) -> dict:
    global items_catalog
    await asyncio.sleep(10)
    items_catalog = await ItemsCatalog.start_sync(pool, bot_id)
    logging.info(f"items_catalog подключен")