import asyncio
import asyncpg
import logging
from datetime import datetime

from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.database.db import customets_update_db
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.APIs.pasiflora_synchronizer import PasifloraSynchronizer

class Customers(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, bot_id: str, interval: int) -> None:
        super().__init__(pool, bot_id, interval)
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

        records = []
        # Обрабатываем каждого клиента
        for customer in customers:
            attributes = customer.get('attributes', {})
            bonus_group_data = customer.get('relationships', {}).get('bonusGroup', {}).get('data')

            customer_id = customer.get('id')
            customer_title = attributes.get('title')
            customer_birthday = datetime.fromisoformat(attributes.get('birthday')) if attributes.get('birthday') else None
            customer_email = attributes.get('email')
            customer_instagram = attributes.get('instagram')
            customer_status = attributes.get('status')
            customer_is_person = attributes.get('isPerson')
            customer_bonus_card = attributes.get('bonusCard')
            customer_notes = attributes.get('notes')
            customer_average_check = attributes.get('averageCheck')
            customer_orders_amount = attributes.get('ordersAmount')
            customer_orders_qty = attributes.get('ordersQty')
            customer_created_at = datetime.fromisoformat(attributes.get('createdAt')) if attributes.get('createdAt') else None
            customer_updated_at = datetime.fromisoformat(attributes.get('updatedAt')) if attributes.get('updatedAt') else None
            customer_spent_points = attributes.get('spentPoints')
            customer_current_points = attributes.get('currentPoints')
            customer_gender = attributes.get('gender')
            customer_phone = attributes.get('phone')
            customer_revision = attributes.get('revision')
            customer_country_code = str(attributes.get('countryCode')) if attributes.get('countryCode') is not None else None
            bonus_group_id = int(bonus_group_data.get('id')) if bonus_group_data and bonus_group_data.get('id') is not None else None

            record = (self.bot_id,
                customer_id, customer_title, customer_birthday, customer_email, customer_instagram, 
                customer_status, customer_is_person, customer_bonus_card, customer_notes, customer_average_check, 
                customer_orders_amount, customer_orders_qty, customer_created_at, customer_updated_at, customer_spent_points,
                customer_current_points, customer_gender, customer_phone, customer_revision, customer_country_code, 
                bonus_group_id
            )
            records.append(record)

        # Сохраняем идентификаторы для избежания дублирования
        self.remote_ids = [customer.get('id') for customer in customers if customer.get('id')]
        return records
    
    async def update_db(self, records) -> None:
        await customets_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "Customers":
        # Интервал обновления
        interval = 3 * 60 * 60

        instance = cls(pool, bot_id, interval)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
customers: Customers | None = None
async def init_customers(pool, bot_id) -> None:
    global customers
    await asyncio.sleep(10)
    customers = await Customers.start_sync(pool, bot_id)
    logging.info(f"customers подключен")
