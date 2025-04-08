import uuid
import logging
import asyncio

from aiogram.types import Message
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram import Bot, Dispatcher, Router, types
from aiogram.client.default import DefaultBotProperties
from aiogram.utils.text_decorations import markdown_decoration as md

from src.database.db_connection import db_conn
from src.modules.connections.telegram.auth_telegram import bot_config
from src.modules.bot.utils.notifications import send_notification_telegram
from src.modules.connections.crm.pasiflora.APIs.POST.create_new_order import process_order_data

# Глобальный order_queue можно оставить, но желательно, чтобы заказы фильтровались по bot_id
order_queue = asyncio.Queue()

# Словарь для управления "потоками" диалогов с пользователями
user_threads = {}

async def process_order_queue(bot: Bot, bot_id: str, personal_chat: int, group_chat: int, channel_id: int):
    """
    Фоновая задача, обрабатывающая заказы, отфильтрованные по bot_id.
    """
    while True:
        order_data = await order_queue.get()
        if order_data.get("bot_id") != bot_id:
            order_queue.task_done()
            continue

        try:
            logging.info(f"[QUEUE-{bot_id}] Обработка заказа: {order_data}")
            asyncio.create_task(process_order_data(bot_id, order_data))

            target = order_data.get("target", "group")
            chat_map = {
                "personal": personal_chat,
                "channel": channel_id
            }
            chat_id = chat_map.get(target, group_chat)

            asyncio.create_task(send_notification_telegram(bot, chat_id, order_data))
        except Exception as e:
            logging.error(f"[QUEUE-{bot_id}] Ошибка обработки заказа: {e}")
        finally:
            order_queue.task_done()

async def AI_manager(bot_id: str):
    """
    Запуск работы AI-менеджера
    """
    try:
        bot_token, personal_chat, group_chat, channel_id = await bot_config(bot_id)
    except Exception as e:
        logging.error(f"Ошибка получения конфигурации для {bot_id}: {e}")
        return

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
        """
        Обработчик всех входящих сообщений AI-менеджером.
        """
        if message.text and message.text.startswith('/'):
            return
        
        user_id = message.from_user.id
        if user_id not in user_threads:
            thread_id = str(uuid.uuid4())
            user_threads[user_id] = thread_id
            logging.info(f"[{bot_id}] Создан новый поток для пользователя {user_id}: {thread_id}")
        else:
            thread_id = user_threads[user_id]
            logging.info(f"[{bot_id}] Используется существующий поток для пользователя {user_id}: {thread_id}")
        
        user_content = message.text.strip()
        response = f"Эхо: {user_content}"
        await message.reply(md.quote(response), parse_mode=ParseMode.MARKDOWN_V2)

    # Запуск фоновой задачи
    asyncio.create_task(process_order_queue(bot, bot_id, personal_chat, group_chat, channel_id))
    logging.info(f"[{bot_id}] Запущены фоновые задачи (polling, очередь заказов).")
    try:
        pool = await db_conn.init_db_pool()
        logging.debug("Пул БД для AI-менеджера открыт")
        await dp.start_polling(bot, handle_signals=False)
    finally:
        logging.info(f"[{bot_id}] Бот остановлен.")
        if pool is not None:
            await pool.close()
            logging.debug("Пул БД для AI-менеджера закрыт")