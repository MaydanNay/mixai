import asyncio
import logging
from datetime import datetime

from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db import customets_update_db
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_synchronizer import PasifloraSynchronizer

class Customers(PasifloraSynchronizer):
    def __init__(self, pool, interval, base_url, headers):
        super().__init__(pool, interval, base_url, headers)
        self.remote_ids: list[str] = []

    async def fetch_data(self) -> dict | None:
        url = f'{self.base_url}/customers'
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logging.error(f'Ошибка {response.status}: {text}')
                return await response.json()
        except Exception as e:
            logging.error(f'Ошибка при выполнении запроса: {e}')
            return None

    async def process_data(self, data: dict) -> list:
        customers = data.get('data', [])
        if not customers:
            logging.warning('Данные о клиентах отсутствуют, добавляю как "Новый клиент"')
            return []

        # Собираем список идентификаторов клиентов
        self.remote_ids = [customer.get('id') for customer in customers if customer.get('id')]
        
        # Создаём задачи для обработки каждого клиента
        tasks = [self._save_customer_to_db(customer) for customer in customers]
        records = await asyncio.gather(*tasks)
        return records

    async def _save_customer_to_db(self, customer: dict) -> tuple:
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

        record = (
            customer_id, title, birthday, email, instagram, status, is_person, bonus_card, notes,
            average_check, orders_amount, orders_qty, created_at, updated_at, spent_points,
            current_points, gender, phone, revision, country_code, bonus_group_id
        )
        return record
    
    async def update_db(self, records):
        await customets_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "Customers":
        auth_data = await pasiflora_connection(bot_id)
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал обновления
        interval = 1 * 60

        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
customers: Customers | None = None
async def init_customers(pool, bot_id) -> dict:
    global customers
    await asyncio.sleep(10)
    customers = await Customers.start_sync(pool, bot_id)
    logging.info(f"customers подключен")
