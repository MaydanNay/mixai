import json
import asyncio
import logging
import asyncpg
from datetime import datetime
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

# Интервал обновления (в секундах)
interval = 5 * 60

# SQL-запрос для создания таблицы customers
CREATE_CUSTOMERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    title TEXT,
    birthday TIMESTAMPTZ,
    email TEXT,
    instagram TEXT,
    status TEXT,
    is_person BOOLEAN,
    bonus_card TEXT,
    notes TEXT,
    average_check NUMERIC,
    orders_amount NUMERIC,
    orders_qty NUMERIC,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    spent_points NUMERIC,
    current_points NUMERIC,
    gender TEXT,
    phone TEXT,
    revision INTEGER,
    country_code TEXT,
    bonus_group_id INTEGER
);
"""

class CustomersList(PasifloraSynchronizer):
    
    def __init__(self, pool, interval, base_url, headers):
        super().__init__(pool, interval, base_url, headers)
        self.customer_cache = {}  # Локальный кэш клиентов

    async def fetch_data(self):
        url = f'{self.base_url}/customers'
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    data = await response.json()
                    customers = data.get('data', [])
                    if not customers:
                        logging.warning('Данные о клиентах отсутствуют, добавляю как "Новый клиент"')
                        return None
                    return customers
                else:
                    error_text = await response.text()
                    logging.error(f'Ошибка получения данных: {response.status} - {error_text}')
                    return None
        except Exception as e:
            logging.error(f'Ошибка подключения: {e}')
            return None

    async def process_data(self, data):
        # Простой passthrough, так как нет дополнительной обработки данных
        return data

    async def _save_customer_to_db(self, conn, customer):
        attributes = customer.get('attributes', {})
        customer_id    = customer.get('id')
        title          = attributes.get('title')
        birthday_str   = attributes.get('birthday')
        birthday       = datetime.fromisoformat(birthday_str) if birthday_str else None
        email          = attributes.get('email')
        instagram      = attributes.get('instagram')
        status         = attributes.get('status')
        is_person      = attributes.get('isPerson')
        bonus_card     = attributes.get('bonusCard')
        notes          = attributes.get('notes')
        average_check  = attributes.get('averageCheck')
        orders_amount  = attributes.get('ordersAmount')
        orders_qty     = attributes.get('ordersQty')
        created_at_str = attributes.get('createdAt')
        updated_at_str = attributes.get('updatedAt')
        created_at     = datetime.fromisoformat(created_at_str) if created_at_str else None
        updated_at     = datetime.fromisoformat(updated_at_str) if updated_at_str else None
        spent_points   = attributes.get('spentPoints')
        current_points = attributes.get('currentPoints')
        gender         = attributes.get('gender')
        phone          = attributes.get('phone')
        revision       = attributes.get('revision')
        country_code   = str(attributes.get('countryCode')) if attributes.get('countryCode') is not None else None

        bonus_group_data = customer.get('relationships', {}).get('bonusGroup', {}).get('data')
        bonus_group_id = bonus_group_data.get('id') if bonus_group_data else None
        bonus_group_id = int(bonus_group_id) if bonus_group_id is not None else None
        # logging.info(f"Данные для customers получены")

        query = """
        INSERT INTO customers (
            id, title, birthday, email, instagram, status, is_person, bonus_card, notes,
            average_check, orders_amount, orders_qty, created_at, updated_at, spent_points,
            current_points, gender, phone, revision, country_code, bonus_group_id
        )
        VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9,
            $10, $11, $12, $13, $14, $15,
            $16, $17, $18, $19, $20, $21
        )
        ON CONFLICT (id) DO UPDATE SET
            title = EXCLUDED.title,
            birthday = EXCLUDED.birthday,
            email = EXCLUDED.email,
            instagram = EXCLUDED.instagram,
            status = EXCLUDED.status,
            is_person = EXCLUDED.is_person,
            bonus_card = EXCLUDED.bonus_card,
            notes = EXCLUDED.notes,
            average_check = EXCLUDED.average_check,
            orders_amount = EXCLUDED.orders_amount,
            orders_qty = EXCLUDED.orders_qty,
            created_at = EXCLUDED.created_at,
            updated_at = EXCLUDED.updated_at,
            spent_points = EXCLUDED.spent_points,
            current_points = EXCLUDED.current_points,
            gender = EXCLUDED.gender,
            phone = EXCLUDED.phone,
            revision = EXCLUDED.revision,
            country_code = EXCLUDED.country_code,
            bonus_group_id = EXCLUDED.bonus_group_id;
        """
        await conn.execute(
            query, customer_id, title, birthday, email, instagram, status, is_person, bonus_card, notes,
            average_check, orders_amount, orders_qty, created_at, updated_at, spent_points,
            current_points, gender, phone, revision, country_code, bonus_group_id
        )
        # logging.info(f"Клиент {customer_id} успешно сохранён в базу данных")
    
    async def update_db(self, customers):
        async with self.pool.acquire() as conn:
            for customer in customers:
                await self._save_customer_to_db(conn, customer)
            remote_ids = [customer.get('id') for customer in customers if customer.get('id')]
            delete_query = "DELETE FROM customers WHERE NOT (id = ANY($1))"
            await conn.execute(delete_query, remote_ids)

    @classmethod
    async def start_sync(cls):
        # load_dotenv('.env', override=True)
        
        access_token, refresh_token, base_url, headers = auth_pasiflora.get_connection_data()
        pool = await db_utils.init_db_pool()
        async with pool.acquire() as conn:
            await conn.execute(CREATE_CUSTOMERS_TABLE_SQL)
        instance = cls(pool, interval, base_url, headers)
        
        # Запускаем общий цикл синхронизации с управлением сессией (setup/close) в базовом классе
        asyncio.create_task(start_synchronizer(instance))
        return instance

# Пример инициализации синхронизации
customers_sync_instance = None
async def init_customers_sync():
    global customers_sync_instance
    
    await asyncio.sleep(10)
    customers_sync_instance = await CustomersList.start_sync()
    
    return logging.info(f"customers_sync_instance подключен")
