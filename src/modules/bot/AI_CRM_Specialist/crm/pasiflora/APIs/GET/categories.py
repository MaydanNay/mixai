import json
import asyncio
import asyncpg
import logging

from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.database.db import categories_update_db
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.APIs.pasiflora_synchronizer import PasifloraSynchronizer

class Categories(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, bot_id: str, interval: int) -> None:
        super().__init__(pool, bot_id, interval)
        self.remote_ids: list[str] = []

    async def fetch_data(self) -> dict | None:
        filter_params = "page[size]=300"
        url = f"{self.base_url}/categories?{filter_params}"
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logging.error(f"Ошибка {response.status}: {text}")
                    return None
                return await response.json()
        except Exception as e:
            logging.error(f'Ошибка при выполнении запроса: {e}')
            return None

    async def process_data(self, data: dict) -> list:
        categories = data.get("data", [])

        records = []
        # Обрабатываем каждую категорию
        for category in categories:
            attributes = category.get("attributes", {})
            relationships = category.get("relationships", {})

            category_id = category.get("id")
            category_type = category.get("type")
            category_title = attributes.get("title")
            category_status = attributes.get("status")
            category_path = attributes.get("path")
            category_path_ids = attributes.get("pathIds")
            category_color = attributes.get("color")
            category_count_public_items = attributes.get("countPublicItems")
            category_deleted = attributes.get("deleted")
            category_revision = attributes.get("revision")
            category_parent = relationships.get("parent", {}).get("data")
            category_group_info = relationships.get("group", {}).get("data")
            category_links = category.get("links")

            record = (self.bot_id,
                category_id, category_type, category_title, category_status,
                json.dumps(category_path) if category_path is not None else None,
                json.dumps(category_path_ids) if category_path_ids is not None else None,
                category_color, category_count_public_items, category_deleted, category_revision,
                json.dumps(category_parent) if category_parent is not None else None,
                json.dumps(category_group_info) if category_group_info is not None else None,
                json.dumps(category_links) if category_links is not None else None,
            )
            records.append(record)

        # Сохраняем идентификаторы для избежания дублирования
        self.remote_ids = [category.get("id") for category in categories if category.get("id")]
        return records

    async def update_db(self, records: list[tuple]) -> None:
        await categories_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "Categories":
        # Интервал синхронизации
        interval = 1 * 60 * 60


        instance = cls(pool, bot_id, interval)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
categories: Categories | None = None
async def init_categories(pool, bot_id) -> None:
    global categories
    await asyncio.sleep(10)
    categories = await Categories.start_sync(pool, bot_id)
    logging.info(f"categories подключен")