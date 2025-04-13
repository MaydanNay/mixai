import uuid
import logging
import asyncio
from typing import Dict

from aiogram.types import Message
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram import Bot, Dispatcher, Router, types
from aiogram.client.default import DefaultBotProperties
# from aiogram.utils.text_decorations import markdown_decoration as md
from aiogram.utils.formatting import Text, Bold, Italic

from src.modules.connections.telegram.auth_telegram import bot_config
from src.modules.bot.utils.notifications import send_notification_telegram
from src.modules.connections.crm.pasiflora.APIs.POST.create_new_order import process_order_data

# Класс для управления очередями заказов и потоками пользователей
class OrderManager:
    def __init__(self):
        self.order_queues: Dict[str, asyncio.Queue] = {}
        self.user_threads: Dict[int, str] = {}

    async def get_queue(self, bot_id: str) -> asyncio.Queue:
        """Получает очередь для указанного bot_id, создавая её при отсутствии."""
        if bot_id not in self.order_queues:
            self.order_queues[bot_id] = asyncio.Queue()
            logging.info(f"[{bot_id}] Создана новая очередь заказов.")
        return self.order_queues[bot_id]

    async def enqueue_order(self, bot_id: str, order_data: dict):
        """Добавляет заказ в очередь для указанного bot_id."""
        queue = await self.get_queue(bot_id)
        await queue.put(order_data)
        logging.info(f"[{bot_id}] Заказ добавлен в очередь: {order_data}")

    def get_or_create_user_thread(self, user_id: int) -> str:
        """Получает существующий идентификатор потока пользователя или создает новый."""
        if user_id not in self.user_threads:
            thread_id = str(uuid.uuid4())
            self.user_threads[user_id] = thread_id
            logging.info(f"Создан новый поток для пользователя {user_id}: {thread_id}")
        else:
            thread_id = self.user_threads[user_id]
            logging.info(f"Используется существующий поток для пользователя {user_id}: {thread_id}")
        return thread_id

# Глобальный экземпляр OrderManager (единственное место для хранения очередей и потоков)
order_manager = OrderManager()

# Фоновая задача для параллельной обработки заказов для конкретного bot_id
async def process_order_queue_parallel(bot: Bot, queue: asyncio.Queue, bot_id: str,
                                         personal_chat: int, group_chat: int, channel_id: int):
    while True:
        logging.debug(f"[QUEUE-{bot_id}] Ожидание заказа в очереди...")
        order_data = await queue.get()
        try:
            logging.info(f"[QUEUE-{bot_id}] Запуск обработки заказа: {order_data}")

            # Запускаем обработку заказа и отправку уведомления параллельно
            # task_order = asyncio.create_task(process_order_data(bot_id, order_data))
            target = order_data.get("target", "group")
            chat_map = {"personal": personal_chat, "channel": channel_id}
            chat_id = chat_map.get(target, group_chat)
            task_notification = asyncio.create_task(send_notification_telegram(bot, chat_id, order_data))

            # # Дожидаемся завершения обеих задач и логгируем результат
            # order_result, notification_result = await asyncio.gather(task_notification, return_exceptions=True)
            # if isinstance(order_result, Exception):
            #     logging.error(f"[QUEUE-{bot_id}] Ошибка обработки заказа: {order_result}")
            # else:
            #     logging.info(f"[QUEUE-{bot_id}] Заказ обработан успешно: {order_result}")

            # if isinstance(notification_result, Exception):
            #     logging.error(f"[QUEUE-{bot_id}] Ошибка отправки уведомления: {notification_result}")
            # else:
            #     logging.info(f"[QUEUE-{bot_id}] Уведомление отправлено успешно: {notification_result}")

        except Exception as e:
            logging.error(f"[QUEUE-{bot_id}] Ошибка в обработчике заказа: {e}")
        finally:
            queue.task_done()

# Фоновая задача мониторинга очередей заказов (опционально)
async def monitor_order_queues():
    while True:
        for bot_id, queue in order_manager.order_queues.items():
            queue_size = queue.qsize()
            logging.info(f"[MONITOR] Для bot_id={bot_id}: очередь заказов содержит {queue_size} элементов")
        await asyncio.sleep(60)  # Проверяем каждые 60 секунд

# Основная функция для запуска AI-менеджера
async def AI_manager(bot_id: str):
    # Попытка получения конфигурации и подключения с ретраями
    while True:
        try:
            bot_token, personal_chat, group_chat, channel_id = await bot_config(bot_id)
            logging.info("Инициализация бота в telegram_bot прошла успешно")
            break
        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка инициализации конфигурации или подключения к БД: {e}")
            logging.info(f"[{bot_id}] Попытка повторного подключения через 10 секунд")
            await asyncio.sleep(10)

    # Получаем очередь заказов для bot_id через OrderManager
    queue = await order_manager.get_queue(bot_id)

    # Инициализируем бота, диспетчер и роутер
    bot = Bot(token=bot_token, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2))
    dp = Dispatcher()
    router = Router()
    dp.include_router(router)

    @router.message(Command(commands=["start"]))
    async def start_command(message: Message):
        response_text = (
            "Привет! Я бот для управления уведомлениями.\n"
            "Напишите любое сообщение для старта"
        )
        await message.answer(response_text, parse_mode=ParseMode.MARKDOWN_V2)

    @dp.message()
    async def handle_all_messages(message: types.Message):
        # Игнорируем сообщения-команды
        if message.text and message.text.startswith('/'):
            return

        user_id = message.from_user.id
        # Получаем или создаем идентификатор потока пользователя через OrderManager
        thread_id = order_manager.get_or_create_user_thread(user_id)
        logging.info(f"[{bot_id}] Используется поток для пользователя {user_id}: {thread_id}")

        user_content = message.text.strip()
        # response = f"Эхо: {user_content}"
        # await message.reply(md.quote(response), parse_mode=ParseMode.MARKDOWN_V2)

        # Формируем текст с нужными стилями
        formatted_text = Text("Эхо: ", Bold(user_content))
        await message.reply(**formatted_text.as_kwargs())


    # Запускаем фоновую задачу для обработки очереди заказов
    asyncio.create_task(process_order_queue_parallel(bot, queue, bot_id, personal_chat, group_chat, channel_id))
    logging.info(f"[{bot_id}] Запущены фоновые задачи (polling, очередь заказов).")

    # Запускаем задачу мониторинга очередей заказов (опционально)
    # asyncio.create_task(monitor_order_queues())

    # Основной цикл polling с перезапуском при ошибках
    while True:
        try:
            await dp.start_polling(bot, handle_signals=False)
        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка во время polling: {e}. Перезапуск через 5 секунд.")
            await asyncio.sleep(5)