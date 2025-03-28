import asyncio
import aiohttp
import logging

from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.APIs.pasiflora_connection import pasiflora_connection

class PasifloraSynchronizer:
    def __init__(self, pool, bot_id, interval):
        self.pool = pool
        self.bot_id = bot_id
        self.interval = interval
        self.base_url = None
        self.headers = None
        self.session = None

    async def run(self):
        """
        Создаём собственную сессию, если её ещё нет
        """
        async with aiohttp.ClientSession() as session:
            self.session = session
            while True:
                auth_data = await pasiflora_connection(self.bot_id)
                self.base_url = auth_data[2]
                self.headers = auth_data[3]
                try:
                    data = await self.fetch_data()
                    if data is None:
                        await asyncio.sleep(self.interval)
                        continue
                    records = await self.process_data(data)
                    await self.update_db(records)
                except asyncio.CancelledError:
                    logging.info("Задача синхронизации отменена внутри цикла run()")
                    raise
                except Exception as e:
                    logging.exception(f"Ошибка в основном цикле синхронизации: {e}")
                await asyncio.sleep(self.interval)

    # Обязательные методы в дочерних классах
    async def fetch_data(self):
        raise NotImplementedError("Метод fetch_data должен быть реализован в дочернем классе")

    async def process_data(self, data):
        raise NotImplementedError("Метод process_data должен быть реализован в дочернем классе")

    async def update_db(self, records):
        raise NotImplementedError("Метод update_db должен быть реализован в дочернем классе")

    async def start_synchronizer(self):
        while True:
            try:
                await self.run()
            except Exception as e:
                logging.exception(f"Синхронизатор завершился с ошибкой или был отменён: {e}. Перезапуск через 5 секунд...")
            finally:
                await asyncio.sleep(7)