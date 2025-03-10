import asyncio
import asyncpg
import logging
import json
from datetime import datetime, timedelta, date
from dateutil import parser
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

interval = 5 * 60  # Интервал синхронизации в секундах

# SQL-запрос для создания таблицы orders_list со структурированными столбцами
CREATE_ORDERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS orders_list (
    id TEXT PRIMARY KEY,
    order_type TEXT,
    status TEXT,
    order_date DATE,
    doc_no TEXT,
    description TEXT,
    budget NUMERIC,
    due_time TIMESTAMPTZ,
    delivery BOOLEAN,
    delivery_comments TEXT,
    delivery_city TEXT,
    delivery_street TEXT,
    delivery_house TEXT,
    delivery_apartment TEXT,
    delivery_building TEXT,
    delivery_time_from TIMESTAMPTZ,
    delivery_time_to TIMESTAMPTZ,
    delivery_contact TEXT,
    delivery_phone_number TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    updated_status_at TIMESTAMPTZ,
    modified_at TIMESTAMPTZ,
    fiscal BOOLEAN,
    fiscalized BOOLEAN,
    by_bonuses BOOLEAN,
    posted BOOLEAN,
    posted_at TIMESTAMPTZ,
    cancel_comment TEXT,
    total_amount NUMERIC,
    payments_amount NUMERIC,
    is_external BOOLEAN,
    external_id TEXT,
    delivery_status TEXT,
    fiscalized_at TIMESTAMPTZ,
    revision INTEGER,
    amo_lead_id TEXT,
    delivery_phone_code TEXT,
    source_id TEXT,
    store_id TEXT,
    customer_id TEXT,
    posted_by_id TEXT,
    created_by_id TEXT,
    locked_by_id TEXT,
    pending_payments JSONB,
    self_link TEXT
);
"""

class OrderList(PasifloraSynchronizer):
    def __init__(self, pool, interval, base_url, headers):
        super().__init__(pool, interval, base_url, headers)
        self.orders_cache = {}
        self.remote_ids = []

    async def fetch_data(self):
        url = f"{self.base_url}/orders?include=lines&page[size]=300"
        async with self.session.get(url, headers=self.headers) as response:
            if response.status != 200:
                text = await response.text()
                logging.error(f"Ошибка {response.status}: {text}")
                return None
            return await response.json()

    async def process_data(self, data):
        if isinstance(data, list):
            orders = data
        else:
            orders = data.get("data", [])

        # logging.info(json.dumps(data, indent=4, ensure_ascii=False))  

        self.remote_ids = [order.get("id") for order in orders if order.get("id")]
        records = []
        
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
                order_id,
                order_type,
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
            # logging.info(f"Данные для order_list получены")

        return records

    async def update_db(self, records):
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                INSERT INTO orders_list (
                    id, order_type, status, order_date, doc_no, description, budget, due_time,
                    delivery, delivery_comments, delivery_city, delivery_street, delivery_house,
                    delivery_apartment, delivery_building, delivery_time_from, delivery_time_to,
                    delivery_contact, delivery_phone_number, created_at, updated_at, updated_status_at,
                    modified_at, fiscal, fiscalized, by_bonuses, posted, posted_at, cancel_comment,
                    total_amount, payments_amount, is_external, external_id, delivery_status,
                    fiscalized_at, revision, amo_lead_id, delivery_phone_code, source_id, store_id,
                    customer_id, posted_by_id, created_by_id, locked_by_id, pending_payments, self_link
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8,
                    $9, $10, $11, $12, $13,
                    $14, $15, $16, $17,
                    $18, $19, $20, $21, $22,
                    $23, $24, $25, $26, $27, $28,
                    $29, $30, $31, $32, $33,
                    $34, $35, $36, $37, $38, $39,
                    $40, $41, $42, $43, $44, $45, $46
                )
                ON CONFLICT (id) DO UPDATE
                SET order_type = EXCLUDED.order_type,
                    status = EXCLUDED.status,
                    order_date = EXCLUDED.order_date,
                    doc_no = EXCLUDED.doc_no,
                    description = EXCLUDED.description,
                    budget = EXCLUDED.budget,
                    due_time = EXCLUDED.due_time,
                    delivery = EXCLUDED.delivery,
                    delivery_comments = EXCLUDED.delivery_comments,
                    delivery_city = EXCLUDED.delivery_city,
                    delivery_street = EXCLUDED.delivery_street,
                    delivery_house = EXCLUDED.delivery_house,
                    delivery_apartment = EXCLUDED.delivery_apartment,
                    delivery_building = EXCLUDED.delivery_building,
                    delivery_time_from = EXCLUDED.delivery_time_from,
                    delivery_time_to = EXCLUDED.delivery_time_to,
                    delivery_contact = EXCLUDED.delivery_contact,
                    delivery_phone_number = EXCLUDED.delivery_phone_number,
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at,
                    updated_status_at = EXCLUDED.updated_status_at,
                    modified_at = EXCLUDED.modified_at,
                    fiscal = EXCLUDED.fiscal,
                    fiscalized = EXCLUDED.fiscalized,
                    by_bonuses = EXCLUDED.by_bonuses,
                    posted = EXCLUDED.posted,
                    posted_at = EXCLUDED.posted_at,
                    cancel_comment = EXCLUDED.cancel_comment,
                    total_amount = EXCLUDED.total_amount,
                    payments_amount = EXCLUDED.payments_amount,
                    is_external = EXCLUDED.is_external,
                    external_id = EXCLUDED.external_id,
                    delivery_status = EXCLUDED.delivery_status,
                    fiscalized_at = EXCLUDED.fiscalized_at,
                    revision = EXCLUDED.revision,
                    amo_lead_id = EXCLUDED.amo_lead_id,
                    delivery_phone_code = EXCLUDED.delivery_phone_code,
                    source_id = EXCLUDED.source_id,
                    store_id = EXCLUDED.store_id,
                    customer_id = EXCLUDED.customer_id,
                    posted_by_id = EXCLUDED.posted_by_id,
                    created_by_id = EXCLUDED.created_by_id,
                    locked_by_id = EXCLUDED.locked_by_id,
                    pending_payments = EXCLUDED.pending_payments,
                    self_link = EXCLUDED.self_link;
                """
                await connection.executemany(update_query, records)

                if self.remote_ids:
                    delete_query = "DELETE FROM orders_list WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, self.remote_ids)
                else:
                    logging.warning("Список идентификаторов пуст, удаление записей пропущено.")

    @classmethod
    async def start_sync(cls):
        # Получаем параметры подключения к API
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
        pool = await db_utils.init_db_pool()
        async with pool.acquire() as connection:
            await connection.execute(CREATE_ORDERS_TABLE_SQL)
        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(start_synchronizer(instance))
        return instance

order_list_instance = None
async def init_order_list():
    global order_list_instance

    await asyncio.sleep(10)
    order_list_instance = await OrderList.start_sync()
    return logging.info(f"order_list_instance подключен")



