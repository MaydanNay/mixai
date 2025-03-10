import asyncio
import asyncpg
import aiohttp
import logging
from datetime import datetime
from utils.download_images_pasiflora import download_images_combined
from services.data_cache import cache_manager
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

interval = 3 * 60
access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()

# Обновлённая схема с новым столбцом category_title (TEXT)
CREATE_ITEMS_CATALOG_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS items_catalog (
    id TEXT PRIMARY KEY,
    type TEXT,
    item_id TEXT,
    item_type TEXT,
    title TEXT,
    active_points INTEGER,
    min_price NUMERIC,
    max_price NUMERIC,
    updated_at TIMESTAMP,
    public BOOLEAN,
    fractional BOOLEAN,
    revision INTEGER,
    deleted BOOLEAN,
    category_id TEXT,
    category_title TEXT,
    images_ids TEXT,
    images_urls TEXT
);
"""

class ItemsCatalog(PasifloraSynchronizer):
    
    def __init__(self, pool, interval, base_url, headers):
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
        super().__init__(pool, interval, base_url, headers)
        self.catalog_cache = {}
        self.remote_ids = []
        self.global_image_index = 1
        self.global_index_lock = asyncio.Lock()

    async def fetch_catalog_for_category(self, category_id):
        url = f"{self.base_url}/catalog/{category_id}?include=logo&page[size]=300"
        async with self.session.get(url, headers=self.headers) as response:
            if response.status != 200:
                text = await response.text()
                logging.error(f"Ошибка {response.status} при получении каталога для категории {category_id}: {text}")
                return {"data": [], "included": []}
            data = await response.json()
            data.pop("meta", None)
            return {"data": data.get("data", []), "included": data.get("included", [])}
    
    async def fetch_data(self):
        # Интегрированная логика получения категорий и их каталогов
        categories_result = await cache_manager.get_categories_cache()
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
            # logging.info(f"Для категории '{title}' получено {len(catalogs[idx].get('data', []))} товаров.")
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
        
        # Если имеется логотип, вызываем download_images_combined для его скачивания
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
            category_data.get("id") or category_id,  # category_id
            logo_id if logo_id else "",
            logo_public_url
        )

    async def process_data(self, data):
        all_items = []
        for category in data:
            catalog = category.get("catalog", {})
            data_items = catalog.get("data", [])
            included_items = catalog.get("included", [])
            
            # Формируем словарь для сопоставления изображений логотипов
            image_mapping = {}
            for incl in included_items:
                if incl.get("type") == "images":
                    incl_attr = incl.get("attributes", {})
                    image_mapping[incl.get("id")] = incl_attr.get("file")
            tasks = [self.process_single_item(item, image_mapping, category["id"]) for item in data_items]
            items = await asyncio.gather(*tasks)
            all_items.extend(items)
        self.remote_ids = [item[0] for item in all_items if item[0]]
        
        # Получаем данные категорий из кэша
        raw_categories = await cache_manager.get_categories_cache()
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

    async def update_db(self, records):
        async with self.pool.acquire() as connection:
            # Обеспечиваем, что таблица items_catalog существует
            await connection.execute(CREATE_ITEMS_CATALOG_TABLE_SQL)
            update_query = """
            INSERT INTO items_catalog (
                id, type, item_id, item_type, title, active_points, min_price, max_price,
                updated_at, public, fractional, revision, deleted, category_id, category_title, images_ids, images_urls
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17
            )
            ON CONFLICT (id) DO UPDATE SET
                type = EXCLUDED.type,
                item_id = EXCLUDED.item_id,
                item_type = EXCLUDED.item_type,
                title = EXCLUDED.title,
                active_points = EXCLUDED.active_points,
                min_price = EXCLUDED.min_price,
                max_price = EXCLUDED.max_price,
                updated_at = EXCLUDED.updated_at,
                public = EXCLUDED.public,
                fractional = EXCLUDED.fractional,
                revision = EXCLUDED.revision,
                deleted = EXCLUDED.deleted,
                category_id = EXCLUDED.category_id,
                category_title = EXCLUDED.category_title,
                images_ids = EXCLUDED.images_ids,
                images_urls = EXCLUDED.images_urls;
            """

            async with connection.transaction():
                if records:
                    await connection.executemany(update_query, records)
                if self.remote_ids:
                    delete_query = "DELETE FROM items_catalog WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, self.remote_ids)
                else:
                    logging.warning("Список идентификаторов пуст, удаление записей пропущено.")
                
                # logging.info(json.dumps(spec_records, indent=4, ensure_ascii=False, default=str))

    @classmethod
    async def start_sync(cls, interval=3 * 60):
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
        pool = await db_utils.init_db_pool()
        async with pool.acquire() as connection:
            await connection.execute(CREATE_ITEMS_CATALOG_TABLE_SQL)
        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(start_synchronizer(instance))
        return instance

catalog_instance = None

async def init_catalog_instance():
    global catalog_instance
    await asyncio.sleep(10)
    catalog_instance = await ItemsCatalog.start_sync()
    return logging.info(f"catalog_instance подключен")


