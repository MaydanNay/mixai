import json
import asyncio
import asyncpg
import logging
from dateutil import parser

from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.database.db import order_update_db
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.APIs.pasiflora_synchronizer import PasifloraSynchronizer

class Order(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, bot_id: str, interval: int) -> None:
        super().__init__(pool, bot_id, interval)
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

        records = []
        # Обрабатываем каждый отфильтрованный заказ и формируем кортеж с данными
        for order in orders:
            order_id = order.get("id")
            order_type = order.get("type")
            attributes = order.get("attributes", {})
            order_date = parser.isoparse(attributes.get("date")).date() if attributes.get("date") else None
            created_at = parser.isoparse(attributes.get("createdAt")) if attributes.get("createdAt") else None
            updated_at = parser.isoparse(attributes.get("updatedAt")) if attributes.get("updatedAt") else None
            updated_status_at = parser.isoparse(attributes.get("updatedStatusAt")) if attributes.get("updatedStatusAt") else None
            modified_at = parser.isoparse(attributes.get("modifiedAt")) if attributes.get("modifiedAt") else None
            due_time = parser.isoparse(attributes.get("dueTime")) if attributes.get("dueTime") else None
            delivery_time_from = parser.isoparse(attributes.get("deliveryTimeFrom")) if attributes.get("deliveryTimeFrom") else None
            delivery_time_to = parser.isoparse(attributes.get("deliveryTimeTo")) if attributes.get("deliveryTimeTo") else None
            posted_at = parser.isoparse(attributes.get("postedAt")) if attributes.get("postedAt") else None
            fiscalized_at = parser.isoparse(attributes.get("fiscalizedAt")) if attributes.get("fiscalizedAt") else None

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

            record = (self.bot_id,
                order_id, order_type,
                attributes.get("status"),
                order_date,
                attributes.get("docNo"),
                attributes.get("description"),
                attributes.get("budget"),
                due_time,
                attributes.get("delivery"),
                attributes.get("deliveryComments"),
                attributes.get("deliveryCity"),
                attributes.get("deliveryStreet"),
                attributes.get("deliveryHouse"),
                attributes.get("deliveryApartment"),
                attributes.get("deliveryBuilding"),
                delivery_time_from,
                delivery_time_to,
                attributes.get("deliveryContact"),
                attributes.get("deliveryPhoneNumber"),
                created_at,
                updated_at,
                updated_status_at,
                modified_at,
                attributes.get("fiscal"),
                attributes.get("fiscalized"),
                attributes.get("byBonuses"),
                attributes.get("posted"),
                posted_at,
                attributes.get("cancelComment"),
                attributes.get("totalAmount"),
                attributes.get("paymentsAmount"),
                attributes.get("isExternal"),
                attributes.get("externalId"),
                attributes.get("deliveryStatus"),
                fiscalized_at,
                attributes.get("revision"),
                attributes.get("amoLeadId"),
                attributes.get("deliveryPhoneCode"),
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

        # Сохраняем идентификаторы для избежания дублирования
        self.remote_ids = [order.get("id") for order in orders if order.get("id")]
        return records

    async def update_db(self, records: list[tuple]) -> None:
        await order_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "Order":        
        # Интервал синхронизации
        interval = 1 * 60

        instance = cls(pool, bot_id, interval)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
orders: Order | None = None
async def init_orders(pool, bot_id) -> None:
    global orders
    await asyncio.sleep(10)
    orders = await Order.start_sync(pool, bot_id)
    logging.info(f"orders подключен")