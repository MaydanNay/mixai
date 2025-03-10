import asyncio
import aiohttp
import logging

# Базовый класс для синхронизации данных
class PasifloraSynchronizer:
    def __init__(self, pool, interval, base_url, headers):
        self.pool = pool
        self.interval = interval
        self.base_url = base_url
        self.headers = headers
        self.cache = {}
        self.session = None

    async def run(self):
        """
        Создаём собственную сессию, если её ещё нет
        """
        async with aiohttp.ClientSession() as session:
            self.session = session
            while True:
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

    async def fetch_data(self):
        raise NotImplementedError("Метод fetch_data должен быть реализован в дочернем классе")

    async def process_data(self, data):
        raise NotImplementedError("Метод process_data должен быть реализован в дочернем классе")

    async def update_db(self, records):
        raise NotImplementedError("Метод update_db должен быть реализован в дочернем классе")

async def start_synchronizer(synchronizer: PasifloraSynchronizer):
    while True:
        try:
            logging.info("Запуск синхронизатора...")
            await synchronizer.run()
        except Exception as e:
            logging.exception(f"Синхронизатор завершился с ошибкой или был отменён: {e}. Перезапуск через 5 секунд...")
        finally:
            await asyncio.sleep(5)