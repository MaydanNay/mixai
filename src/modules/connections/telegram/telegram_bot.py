import uuid
import logging
import asyncio
from typing import Dict

from aiogram import Bot, Dispatcher, Router, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.text_decorations import markdown_decoration as md

from src.modules.connections.telegram.auth_telegram import bot_config
from src.modules.bot.utils.notifications import send_notification_telegram

class OrderManager:
    """Хранит очереди заказов по bot_id и «потоки» пользователей"""
    def __init__(self):
        self.order_queues: Dict[str, asyncio.Queue] = {}
        self.user_threads: Dict[int, str] = {}

    async def get_queue(self, bot_id: str) -> asyncio.Queue:
        if bot_id not in self.order_queues:
            self.order_queues[bot_id] = asyncio.Queue()
            logging.info(f"[{bot_id}] Создана новая очередь заказов.")
        return self.order_queues[bot_id]

    async def enqueue_order(self, bot_id: str, order_data: dict):
        queue = await self.get_queue(bot_id)
        await queue.put(order_data)
        logging.info(f"[{bot_id}] Заказ добавлен в очередь: {order_data}")

    def get_or_create_user_thread(self, user_id: int) -> str:
        if user_id not in self.user_threads:
            thread_id = str(uuid.uuid4())
            self.user_threads[user_id] = thread_id
            logging.info(f"Создан новый поток для пользователя {user_id}: {thread_id}")
        else:
            thread_id = self.user_threads[user_id]
            logging.info(f"Используется существующий поток для пользователя {user_id}: {thread_id}")
        return thread_id

order_manager = OrderManager()

async def process_order_queue_parallel(
    bot: Bot,
    queue: asyncio.Queue,
    bot_id: str,
    personal_chat: int,
    group_chat: int,
    channel_id: int
):
    """Фоновая задача: параллельная обработка заказов из очереди"""
    chat_map = {
        "personal": personal_chat,
        "group":     group_chat,
        "channel":   channel_id,
    }

    while True:
        logging.debug(f"[QUEUE-{bot_id}] Ожидание заказа в очереди...")
        order_data = await queue.get()
        try:
            target = order_data.get("target", "group")
            chat_id = chat_map.get(target, group_chat)
            await send_notification_telegram(bot, chat_id, order_data)
        except Exception as e:
            logging.error(f"[QUEUE-{bot_id}] Ошибка в обработчике заказа: {e}")
        finally:
            queue.task_done()

async def monitor_order_queues():
    """
    Мониторинг размеров очередей
    """
    while True:
        for bot_id, queue in order_manager.order_queues.items():
            logging.info(f"[MONITOR] Для bot_id={bot_id}: очередь содержит {queue.qsize()} элементов")
        await asyncio.sleep(60)


async def telegram_bot(bot_id: str):
    """
    Основная функция запуска Telegram‑бота
    """
    # 1) Инициализация конфига бота (с повторными попытками)
    while True:
        try:
            bot_token, personal_chat, group_chat, channel_id = await bot_config(bot_id)
            logging.info(f"[{bot_id}] Конфигурация получена успешно")
            break
        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка при получении конфигурации: {e}")
            logging.info(f"[{bot_id}] Повторная попытка через 10 секунд")
            await asyncio.sleep(10)

    # 2) Получаем очередь для этого bot_id
    queue = await order_manager.get_queue(bot_id)

    # 3) Инициализируем Bot, Dispatcher и Router
    bot = Bot(
        token=bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2)
    )
    dp = Dispatcher()
    router = Router()
    dp.include_router(router)

    # 4) Хендлер команды /start
    @router.message(Command(commands=["start"]))
    async def start_command(message: Message):
        text = (
            "Привет! Я бот для управления уведомлениями.\n"
            "Напишите любое сообщение для старта."
        )
        await message.answer(text)

    # 5) Хендлер всех остальных текстовых сообщений
    @router.message()
    async def handle_all_messages(message: Message):
        # Игнорируем все команды
        if not message.text or message.text.startswith('/'):
            return

        user_id = message.from_user.id
        order_manager.get_or_create_user_thread(user_id)

        user_content = message.text.strip()
        escaped = md.escape_md(user_content)          # экранируем спецсимволы :contentReference[oaicite:0]{index=0}
        quoted = md.quote(f"Эхо: {escaped}")          # добавляем "> " в начало :contentReference[oaicite:1]{index=1}
        await message.reply(quoted)

    # 6) Запускаем фоновую задачу обработки очереди
    asyncio.create_task(
        process_order_queue_parallel(
            bot, queue, bot_id,
            personal_chat, group_chat, channel_id
        )
    )
    # (опционально) asyncio.create_task(monitor_order_queues())

    logging.info(f"[{bot_id}] Фоновые задачи запущены. Старт polling...")

    # 7) Запускаем polling и автоматически перезапускаемся при ошибках
    while True:
        try:
            await dp.start_polling(bot, handle_signals=False)
        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка во время polling: {e}. Перезапуск через 5 секунд.")
            await asyncio.sleep(5)
