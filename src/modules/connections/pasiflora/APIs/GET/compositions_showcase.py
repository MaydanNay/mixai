import json
import asyncio
import asyncpg
import logging

from src.modules.connections.pasiflora.database.db import showcase_compositions_update_db
from src.modules.connections.pasiflora.APIs.pasiflora_synchronizer import PasifloraSynchronizer

class ShowcaseCompositions(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, agent_id: str, interval: int) -> None:
        super().__init__(pool, agent_id, interval)

    def extract_included_params(self, included):
        # Собираем словарь для быстрого поиска inventory-items по id
        inventory_lookup = {
            item.get("id"): item
            for item in included
            if item.get("type") == "inventory-items"
        }
        
        # Обрабатываем bouquet-window-lines
        included_compositions = []
        included_compositions_item_types = []
        included_compositions_item_ids = []
        
        for item in included:
            if item.get("type") == "bouquet-window-lines":
                qty = item.get("attributes", {}).get("qty")
                price = item.get("attributes", {}).get("price")
                amount = item.get("attributes", {}).get("amount")
                customFinalAmount = item.get("attributes", {}).get("customFinalAmount")
                
                # Получаем данные связанного inventory-item
                relationship_item = item.get("relationships", {}).get("item", {}).get("data", {})
                item_type = relationship_item.get("type")
                item_id = relationship_item.get("id")
                
                title = None
                if item_type == "inventory-items" and item_id in inventory_lookup:
                    title = inventory_lookup[item_id].get("attributes", {}).get("title")
                
                included_compositions.append({
                    "line_id": item.get("id"),
                    "title": title,
                    "qty": qty,
                    "price": price,
                    "amount": amount,
                    "customFinalAmount": customFinalAmount
                })
                included_compositions_item_types.append(item_type)
                included_compositions_item_ids.append(item_id)
        
        return (
            included_compositions,
            included_compositions_item_types,
            included_compositions_item_ids
        )
    
    async def fetch_data(self):
        """
        Выбираем из БД записи с заполненным bouquet_id для обновления детальной информации.
        """
        try:
            async with self.pool.acquire() as connection:
                rows = await connection.fetch(
                    "SELECT bouquet_id FROM pasiflora.bouquets_showcase WHERE bouquet_id IS NOT NULL;"
                )
            logging.info(f"Найдено записей для обновления: {len(rows)}")
            return rows
        except Exception as e:
            logging.exception(f"Ошибка при выборке данных: {e}")
            return []

    async def process_data(self, rows):
        """
        Обрабатываем данные и кэшируем их в формате:
        """
        records = {}
        for row in rows:
            bouquet_id = row["bouquet_id"]

            detail_url = (
                f"{self.base_url}/bouquets/{bouquet_id}"
                f"?filter[stores]={bouquet_id}&filter[statuses]=demonstrated,edited&search=&page[number]=1&page[size]=300&include=lines,lines.item&sort=-onWindowAt"
            )

            try:
                async with self.session.get(detail_url, headers=self.headers) as response:
                    if response.status == 200:
                        detail_data = await response.json()
                        logging.debug(json.dumps(detail_data, indent=4, ensure_ascii=False))
                        
                        # Извлекаем основные данные букета
                        main_data = detail_data.get("data", {})
                        attributes = main_data.get("attributes", {})
                        
                        # Формируем ключ для кэша
                        cache_key = f"{main_data.get('id')}"
                        # cache_key = f"{attributes.get('title')}_{main_data.get('id')}"

                        
                        # Основная информация для кэширования
                        records[cache_key] = {
                            "bouquet_type": main_data.get("type"),
                            "bouquet_id": main_data.get("id"),
                            "bouquet_title": attributes.get("title"),
                        }
                        
                        # Обрабатываем inventory-items и bouquet-window-lines
                        included_details = detail_data.get("included", [])
                        (   included_compositions,
                            included_compositions_item_types,
                            included_compositions_item_ids
                        ) = self.extract_included_params(included_details)
                        
                        # Добавляем информацию о линиях букета и связанные данные в кэш
                        records[cache_key]["included_compositions"] = included_compositions
                        records[cache_key]["included_compositions_item_types"] = included_compositions_item_types
                        records[cache_key]["included_compositions_item_ids"] = included_compositions_item_ids
                    else:
                        text = await response.text()
                        logging.error(f"Ошибка при получении данных для bouquet_id {bouquet_id}: {response.status} {text}")
            except Exception as e:
                logging.exception(f"Ошибка при обработке записи bouquet_id {bouquet_id}: {e}")

        logging.debug(json.dumps(records, indent=4, ensure_ascii=False))

        # Преобразуем словарь в список кортежей, где порядок элементов соответствует SQL-запросу
        tuples = []
        for rec in records.values():
            tuples.append((
                json.dumps(rec["included_compositions"], ensure_ascii=False),
                json.dumps(rec["included_compositions_item_types"], ensure_ascii=False),
                json.dumps(rec["included_compositions_item_ids"], ensure_ascii=False),
                rec["bouquet_id"]
            ))
        return tuples
    
    async def update_db(self, records):
        """
        Обновляем записи в таблице с сформированными данными.
        """
        await showcase_compositions_update_db(self.pool, records)

    @classmethod
    async def start_sync(cls, pool, agent_id):
        # Интервал синхронизации
        interval = 20 * 60

        instance = cls(pool, agent_id, interval)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
showcase_compositions: ShowcaseCompositions | None = None

async def init_showcase_compositions(pool, agent_id) -> dict:
    global showcase_compositions
    await asyncio.sleep(10)
    showcase_compositions = await ShowcaseCompositions.start_sync(pool, agent_id)
    return logging.info("showcase_compositions подключен")
