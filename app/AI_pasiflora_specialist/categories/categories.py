import asyncio
import asyncpg
import aiohttp
import json
import logging
from datetime import datetime
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

# SQL-запрос для создания таблицы categories
CREATE_CATEGORIES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS categories (
    id TEXT PRIMARY KEY,
    type TEXT,
    title TEXT,
    status TEXT,
    path JSONB,
    path_ids JSONB,
    color TEXT,
    count_public_items INTEGER,
    deleted BOOLEAN,
    revision INTEGER,
    parent JSONB,
    group_info JSONB,
    links JSONB
);
"""

class CategoriesList(PasifloraSynchronizer):
    def __init__(self, pool, interval, base_url, headers):
        super().__init__(pool, interval, base_url, headers)
        self.cache = {}
        self.remote_ids = []  # Список идентификаторов, полученных из данных

    async def fetch_data(self):
        filter_params = "page[size]=300"
        url = f"{self.base_url}/categories?{filter_params}"
        
        async with self.session.get(url, headers=self.headers) as response:
            if response.status != 200:
                text = await response.text()
                logging.error(f"Ошибка {response.status}: {text}")
                return None
            data = await response.json()
            return data.get("data", [])

    # Преобразование данных: извлечение всех полей из полученной структуры
    async def process_data(self, data):
        processed = []
        for record in data:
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
            # logging.info(f"Данные для categories получены")
        return processed

    # Обновление БД: вставка или обновление записей и удаление отсутствующих
    async def update_db(self, records):
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                INSERT INTO categories (
                    id, type, title, status, path, path_ids, color,
                    count_public_items, deleted, revision, parent,
                    group_info, links
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13
                )
                ON CONFLICT (id) DO UPDATE
                SET type = EXCLUDED.type,
                    title = EXCLUDED.title,
                    status = EXCLUDED.status,
                    path = EXCLUDED.path,
                    path_ids = EXCLUDED.path_ids,
                    color = EXCLUDED.color,
                    count_public_items = EXCLUDED.count_public_items,
                    deleted = EXCLUDED.deleted,
                    revision = EXCLUDED.revision,
                    parent = EXCLUDED.parent,
                    group_info = EXCLUDED.group_info,
                    links = EXCLUDED.links;
                """
                records_data = []
                self.remote_ids = []
                for record in records:
                    self.remote_ids.append(record.get("id"))
                    rec = (
                        record.get("id"),
                        record.get("type"),
                        record.get("title"),
                        record.get("status"),
                        json.dumps(record.get("path")) if record.get("path") is not None else None,
                        json.dumps(record.get("path_ids")) if record.get("path_ids") is not None else None,
                        record.get("color"),
                        record.get("count_public_items"),
                        record.get("deleted"),
                        record.get("revision"),
                        json.dumps(record.get("parent")) if record.get("parent") is not None else None,
                        json.dumps(record.get("group_info")) if record.get("group_info") is not None else None,
                        json.dumps(record.get("links")) if record.get("links") is not None else None,
                    )
                    records_data.append(rec)
                await connection.executemany(update_query, records_data)
                if self.remote_ids:
                    delete_query = "DELETE FROM categories WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, self.remote_ids)
                else:
                    logging.warning("Список идентификаторов пуст, удаление записей пропущено.")

    @classmethod
    async def start_sync(cls, interval=3 * 60):
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
        pool = await db_utils.init_db_pool()
        async with pool.acquire() as connection:
            try:
                await connection.execute(CREATE_CATEGORIES_TABLE_SQL)
                logging.info("Таблица categories успешно создана или уже существует.")
            except Exception as e:
                logging.error(f"Ошибка при создании таблицы categories: {e}")
                raise
        instance = cls(pool, interval, BASE_URL, headers)
        
        asyncio.create_task(start_synchronizer(instance))
        return instance

categories_instance = None

async def init_categories_instance():
    global categories_instance
    await asyncio.sleep(10)
    categories_instance = await CategoriesList.start_sync()
    return logging.info(f"categories подключен")