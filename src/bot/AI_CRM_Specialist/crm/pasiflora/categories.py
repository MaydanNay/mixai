import asyncio
import asyncpg
import logging

from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db import categories_update_db
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_synchronizer import PasifloraSynchronizer

class Categories(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, interval: int, base_url: str, headers: dict) -> None:
        super().__init__(pool, interval, base_url, headers)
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
        processed = []
        records = data.get("data", [])
        
        for record in records:
            attributes = record.get("attributes", {})
            relationships = record.get("relationships", {})
            processed_record = {
                "id": record.get("id"),
                "type": record.get("type"),
                "title": attributes.get("title"),
                "status": attributes.get("status"),
                "path": attributes.get("path"),
                "path_ids": attributes.get("pathIds"),
                "color": attributes.get("color"),
                "count_public_items": attributes.get("countPublicItems"),
                "deleted": attributes.get("deleted"),
                "revision": attributes.get("revision"),
                "parent": relationships.get("parent", {}).get("data"),
                "group_info": relationships.get("group", {}).get("data"),
                "links": record.get("links")
            }
            processed.append(processed_record)

        return processed

    async def update_db(self, records: list[tuple]) -> None:
        await categories_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "Categories":
        auth_data = await pasiflora_connection(bot_id)
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал синхронизации
        interval = 1 * 60

        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
categories: Categories | None = None
async def init_categories(pool, bot_id) -> dict:
    global categories
    await asyncio.sleep(10)
    categories = await Categories.start_sync(pool, bot_id)
    logging.info(f"categories подключен")