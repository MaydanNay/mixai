import asyncio
import logging

async def retry_async(func, *args, retries=3, delay=1, **kwargs):
    """
    Вспомогательная функция для повторных попыток выполнения асинхронных операций.
    """
    current_delay = delay
    for attempt in range(1, retries + 1):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logging.error(f"Ошибка при выполнении {func.__name__}, попытка {attempt}/{retries}: {e}")
            if attempt == retries:
                raise
            await asyncio.sleep(current_delay)
            current_delay *= 2