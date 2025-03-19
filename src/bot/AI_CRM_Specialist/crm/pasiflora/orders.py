import json
import asyncio
import asyncpg
import logging
from dateutil import parser

from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db import order_update_db
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_synchronizer import PasifloraSynchronizer

class Order(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, interval: int, base_url: str, headers: dict) -> None:
        super().__init__(pool, interval, base_url, headers)
        self.remote_ids: list[str] = []

    async def fetch_data(self) -> dict | None:
        url = f"{self.base_url}/orders?include=lines&page[size]=300"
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
        orders = data.get("data", [])
        
        # Сохраняем идентификаторы для избежания дублирования
        self.remote_ids = [order.get("id") for order in orders if order.get("id")]
        records = []
        
        # Обрабатываем каждый отфильтрованный заказ и формируем кортеж с данными
        for order in orders:
            order_id = order.get("id")
            order_type = order.get("type")
            attr = order.get("attributes", {})
            order_date = parser.isoparse(attr.get("date")).date() if attr.get("date") else None
            created_at = parser.isoparse(attr.get("createdAt")) if attr.get("createdAt") else None
            updated_at = parser.isoparse(attr.get("updatedAt")) if attr.get("updatedAt") else None
            updated_status_at = parser.isoparse(attr.get("updatedStatusAt")) if attr.get("updatedStatusAt") else None
            modified_at = parser.isoparse(attr.get("modifiedAt")) if attr.get("modifiedAt") else None
            due_time = parser.isoparse(attr.get("dueTime")) if attr.get("dueTime") else None
            delivery_time_from = parser.isoparse(attr.get("deliveryTimeFrom")) if attr.get("deliveryTimeFrom") else None
            delivery_time_to = parser.isoparse(attr.get("deliveryTimeTo")) if attr.get("deliveryTimeTo") else None
            posted_at = parser.isoparse(attr.get("postedAt")) if attr.get("postedAt") else None
            fiscalized_at = parser.isoparse(attr.get("fiscalizedAt")) if attr.get("fiscalizedAt") else None

            rel = order.get("relationships") or {}

            def safe_get(rel_key):
                item = rel.get(rel_key)
                if isinstance(item, dict):
                    data_obj = item.get("data")
                    if isinstance(data_obj, dict):
                        return data_obj.get("id")
                return None

            source_id = safe_get("source")
            store_id = safe_get("store")
            customer_id = safe_get("customer")
            posted_by_id = safe_get("postedBy")
            created_by_id = safe_get("createdBy")
            locked_by_id = safe_get("lockedBy")
            pending_payments = rel.get("pendingPayments", {}).get("data")
            links = order.get("links") or {}
            self_link = links.get("self")

            record = (
                order_id, order_type,
                attr.get("status"),
                order_date,
                attr.get("docNo"),
                attr.get("description"),
                attr.get("budget"),
                due_time,
                attr.get("delivery"),
                attr.get("deliveryComments"),
                attr.get("deliveryCity"),
                attr.get("deliveryStreet"),
                attr.get("deliveryHouse"),
                attr.get("deliveryApartment"),
                attr.get("deliveryBuilding"),
                delivery_time_from,
                delivery_time_to,
                attr.get("deliveryContact"),
                attr.get("deliveryPhoneNumber"),
                created_at,
                updated_at,
                updated_status_at,
                modified_at,
                attr.get("fiscal"),
                attr.get("fiscalized"),
                attr.get("byBonuses"),
                attr.get("posted"),
                posted_at,
                attr.get("cancelComment"),
                attr.get("totalAmount"),
                attr.get("paymentsAmount"),
                attr.get("isExternal"),
                attr.get("externalId"),
                attr.get("deliveryStatus"),
                fiscalized_at,
                attr.get("revision"),
                attr.get("amoLeadId"),
                attr.get("deliveryPhoneCode"),
                source_id,
                store_id,
                customer_id,
                posted_by_id,
                created_by_id,
                locked_by_id,
                json.dumps(pending_payments),
                self_link
            )
            records.append(record)

        return records

    async def update_db(self, records: list[tuple]) -> None:
        await order_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "Order":        
        auth_data = await pasiflora_connection(bot_id)
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал синхронизации
        interval = 1 * 60

        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
orders: Order | None = None
async def init_orders(pool, bot_id) -> dict:
    global orders
    await asyncio.sleep(10)
    orders = await Order.start_sync(pool, bot_id)
    logging.info(f"orders подключен")



