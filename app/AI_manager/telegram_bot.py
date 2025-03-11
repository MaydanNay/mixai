import logging
import asyncio
import os
import uuid
from aiogram import Bot, Dispatcher, Router, types
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.utils.text_decorations import markdown_decoration as md
import database.db_utils as db_utils
from AI_pasiflora_specialist.orders.create_new_order import process_order_data

# Токен бота и chat_id общего чата
BOT_TOKEN = os.getenv('BOT_TOKEN')
chat_id = os.getenv('chat_id')

# Инициализация бота, диспетчера и маршрутизатора
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2))
dp = Dispatcher()
router = Router()
dp.include_router(router)

# Глобальные переменные
order_queue = asyncio.Queue()

# Словарь для управления "потоками" диалогов с пользователями
user_threads = {}

@router.message(Command(commands=["start"]))
async def start_command(message: Message):
    response_text = (
        "Привет! Я бот для управления уведомлениями.\n"
        "Напишите любое сообщение для старта"
    )
    await message.answer(response_text)

def format_order_message(order_data):
    """
    Форматирует данные заказа для уведомления в чат.
    """
    # Извлечение данных клиента
    client_name = md(order_data.get("user_name", "Не указано"))
    client_phone = md(order_data.get("user_phone", "Не указан"))
    
    # Извлечение данных доставки
    delivery_basic = order_data.get("delivery_details", {})
    delivery_address = md(delivery_basic.get("delivery_address", "Не указан"))
    delivery_time = md(delivery_basic.get("delivery_datetime", "Не указан"))
    
    # Извлечение данных букета
    bouquet = order_data.get("bouquet", {})
    bouquet_name = md(bouquet.get("name", "Не указан"))
    bouquet_quantity = md(str(bouquet.get("quantity", "Не указано")))
    bouquet_price = md(str(bouquet.get("price", "Не указан")))
    
    # Извлечение данных дополнительного продукта
    additional_product = order_data.get("additional_product", {})
    additional_product_name = md(additional_product.get("name", "Не указан"))
    additional_product_quantity = md(str(additional_product.get("quantity", "Не указано")))
    additional_product_price = md(str(additional_product.get("price", "Не указан")))
    
    # Остальные данные заказа
    order_type = md(order_data.get("order_type", "Не указан"))
    total_cost = md(str(order_data.get("total_cost", "Не указан")))
    user_instagram = md(order_data.get("user_instagram", "Не указан"))
    user_gender = md(order_data.get("user_gender", "Не указан"))
    
    # Общая информация о заказе
    base = (
        "*Поступил новый заказ*\n\n"
        "👤 *Данные клиента:*\n"
        f"  - Имя клиента: {client_name}\n"
        f"  - Телефон: {client_phone}\n\n"
    )

    # Информация по типу заказа
    if order_type == "Доставка":
        delivery_info = (
            "🚚 *Доставка:*\n"
            f"  - Адрес доставки: {delivery_address}\n"
            f"  - Время доставки: {delivery_time}\n\n"
        )
    elif order_type == "Самовывоз":
        delivery_info = "🚚 *Самовывоз:*\n\n"
    else:
        delivery_info = ""

    # Детали заказа
    order_details = (
        "*Состав заказа:*\n"
        f"💐 *Букет:* {bouquet_name}\n"
        f"  - Количество: {bouquet_quantity}\n"
        f"  - Цена: {bouquet_price}\n\n"
        f"🍫 *Дополнительный продукт:* {additional_product_name}\n"
        f"  - Количество: {additional_product_quantity}\n"
        f"  - Цена: {additional_product_price}\n\n"
        f"💳 *Общая стоимость: {total_cost}*\n"
    )

    # Финальное сообщение
    message_text = base + delivery_info + order_details

    return message_text

async def process_order_queue():
    """
    Постоянный потребитель, который извлекает заказы из очереди и запускает их обработку.
    """
    while True:
        order_data = await order_queue.get()
        try:
            logging.info(f"[QUEUE] Обработка заказа: {order_data}")

            # Запуск асинхронных задач для обработки заказа
            asyncio.create_task(process_order_data(order_data))
            asyncio.create_task(on_new_order(bot=bot, chat_id=chat_id, order_data=order_data))
        except Exception as e:
            logging.info(f"[QUEUE ERROR] Ошибка обработки заказа: {e}")
        finally:
            order_queue.task_done()

# Функция-обработчик нового заказа
async def on_new_order(bot: Bot, chat_id: int, order_data: dict):
    logging.info("Начало обработки нового заказа.")
    message_text = format_order_message(order_data)
    logging.info(f"Формируется уведомление для чата {chat_id}:\n{message_text}")
    try:
        await bot.send_message(chat_id=chat_id, text=message_text, parse_mode=ParseMode.MARKDOWN_V2)
        logging.info("Уведомление успешно отправлено.")
    except Exception as e:
        logging.error(f"Ошибка при отправке уведомления: {e}")

@dp.message()
async def handle_all_messages(message: types.Message):
    # Игнорируем команды
    if message.text.startswith('/'):
        return

    user_content = message.text.strip()
    if not user_content:
        await message.reply("Пожалуйста, введите текст запроса", parse_mode=ParseMode.MARKDOWN_V2)
        return

    # Получаем идентификатор пользователя для управления диалогом
    user_id = message.from_user.id

    # Если для этого пользователя ещё не создан поток, создаём новый
    if user_id not in user_threads:
        thread_id = str(uuid.uuid4())
        user_threads[user_id] = thread_id
        logging.info(f"Создан новый поток для пользователя {user_id}: {thread_id}")
    else:
        thread_id = user_threads[user_id]
        logging.info(f"Используется существующий поток для пользователя {user_id}: {thread_id}")

    # Простой эхо-ответ (заглушка для интеграции с AI)
    response = f"Эхо: {user_content}"
    escaped_response = md(response)
    await message.reply(escaped_response, parse_mode=ParseMode.MARKDOWN_V2)

async def AI_manager_main():
    logging.info("Бот запущен. Ожидание входящих сообщений и заказов.")
    pool = None
    try:
        pool = await db_utils.init_db_pool()
        logging.info("Пул БД для AI-менеджера открыт")
        asyncio.create_task(process_order_queue())
        await dp.start_polling(bot, handle_signals=False)
    finally:
        logging.info("Бот остановлен.")
        if pool is not None:
            await pool.close()
            logging.info("Пул БД для AI-менеджера закрыт")















# import logging
# import asyncio
# import os
# import uuid
# from aiogram import Bot, Dispatcher, Router, types
# from aiogram.types import Message
# from aiogram.filters import Command
# from aiogram.enums import ParseMode
# from aiogram.client.default import DefaultBotProperties
# import database.db_utils as db_utils
# from AI_pasiflora_specialist.orders.create_new_order import process_order_data

# # Токен бота и chat_id общего чата
# BOT_TOKEN = os.getenv('BOT_TOKEN')
# chat_id = os.getenv('chat_id')

# # Инициализация бота, диспетчера и маршрутизатора
# bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2))
# dp = Dispatcher()
# router = Router()
# dp.include_router(router)

# # Глобальные переменные
# order_queue = asyncio.Queue()

# # Словарь для управления "потоками" диалогов с пользователями
# user_threads = {}

# def create_thread():
#     """
#     Создает новый поток для пользователя и возвращает уникальный идентификатор.
#     """
#     # Здесь позднее добавлю логику создания потока через API OpenAI
#     return str(uuid.uuid4())

# def AI_manager_message(thread_id, user_content):
#     """
#     Блокирующая функция, имитирующая обработку сообщения AI-менеджером.
#     """
#     # Здесь позднее добавлю логику обработки сообщения через API OpenAI
#     return f"Эхо: {user_content}"

# async def save_order_data_in_queue(order_data):
#     """
#     Сохраняет данные заказа в очередь.
#     Функция возвращает управление сразу после помещения заказа в очередь.
#     """
#     await order_queue.put(order_data)
#     logging.info(f"[SAVE] Заказ сохранён в очередь: {order_data}")
#     return True

# def escape_markdown_v2(text: str) -> str:
#     """
#     Экранирует специальные символы MarkdownV2.
#     """
#     escape_chars = r'\_*[]()~`>#+-=|{}.!'
#     return ''.join(f'\\{char}' if char in escape_chars else char for char in text)

# @router.message(Command(commands=["start"]))
# async def start_command(message: Message):
#     response_text = (
#         "Привет! Я бот для управления уведомлениями.\n"
#         "Напишите любое сообщение для старта"
#     )
#     await message.answer(response_text)

# def format_order_message(order_data):
#     """
#     Форматирует данные заказа для уведомления в чат.
#     """
#     # Извлечение данных клиента
#     client_name = escape_markdown_v2(order_data.get("user_name", "Не указано"))
#     client_phone = escape_markdown_v2(order_data.get("user_phone", "Не указан"))
    
#     # Извлечение данных доставки
#     delivery_basic = order_data.get("delivery_details", {})
#     delivery_address = escape_markdown_v2(delivery_basic.get("delivery_address", "Не указан"))
#     delivery_time = escape_markdown_v2(delivery_basic.get("delivery_datetime", "Не указан"))
    
#     # Извлечение данных букета
#     bouquet = order_data.get("bouquet", {})
#     bouquet_name = escape_markdown_v2(bouquet.get("name", "Не указан"))
#     bouquet_quantity = escape_markdown_v2(str(bouquet.get("quantity", "Не указано")))
#     bouquet_price = escape_markdown_v2(str(bouquet.get("price", "Не указан")))
    
#     # Извлечение данных дополнительного продукта
#     additional_product = order_data.get("additional_product", {})
#     additional_product_name = escape_markdown_v2(additional_product.get("name", "Не указан"))
#     additional_product_quantity = escape_markdown_v2(str(additional_product.get("quantity", "Не указано")))
#     additional_product_price = escape_markdown_v2(str(additional_product.get("price", "Не указан")))
    
#     # Остальные данные заказа
#     order_type = escape_markdown_v2(order_data.get("order_type", "Не указан"))
#     total_cost = escape_markdown_v2(str(order_data.get("total_cost", "Не указан")))
#     user_instagram = escape_markdown_v2(order_data.get("user_instagram", "Не указан"))
#     user_gender = escape_markdown_v2(order_data.get("user_gender", "Не указан"))
    
#     message_text = (
#         "*Новый заказ*\n\n"
#         "*Данные клиента:*\n"
#         f"👤 *Имя клиента:* {client_name}\n"
#         f"📞 *Телефон:* {client_phone}\n"
#         f"📸 *Instagram:* {user_instagram}\n\n"
#         "*Доставка:*\n"
#         f"🏠 *Адрес доставки:* {delivery_address}\n"
#         f"⏰ *Время доставки:* {delivery_time}\n\n"
#         "*Состав заказа:*\n"
#         f"💐 *Букет:* {bouquet_name}\n"
#         f"   Количество: {bouquet_quantity}\n"
#         f"   Цена: {bouquet_price}\n\n"
#         f"🍫 *Дополнительный продукт:* {additional_product_name}\n"
#         f"   Количество: {additional_product_quantity}\n"
#         f"   Цена: {additional_product_price}\n\n"
#         f"💳 *Общая стоимость:* {total_cost}\n"
#         f"🚚 *Тип заказа:* {order_type}\n\n"
#     )
#     return message_text

# async def process_order_queue():
#     """
#     Постоянный потребитель, который извлекает заказы из очереди и запускает их обработку
#     """
#     while True:
#         order_data = await order_queue.get()
#         try:
#             logging.info(f"[QUEUE] Обработка заказа: {order_data}")

#             # Запуск асинхронных задач для обработки заказа
#             asyncio.create_task(process_order_data(order_data))
#             asyncio.create_task(on_new_order(bot=bot, chat_id=chat_id, order_data=order_data))
#         except Exception as e:
#             logging.info(f"[QUEUE ERROR] Ошибка обработки заказа: {e}")
#         finally:
#             order_queue.task_done()

# # Функция-обработчик нового заказа
# async def on_new_order(bot: Bot, chat_id: int, order_data: dict):
#     logging.info("Начало обработки нового заказа.")
#     message_text = format_order_message(order_data)
#     logging.info(f"Формируется уведомление для чата {chat_id}:\n{message_text}")
#     try:
#         await bot.send_message(chat_id=chat_id, text=message_text, parse_mode=ParseMode.MARKDOWN_V2)
#         logging.info("Уведомление успешно отправлено.")
#     except Exception as e:
#         logging.error(f"Ошибка при отправке уведомления: {e}")

# @dp.message()
# async def handle_all_messages(message: types.Message):
#     # Игнорируем команды
#     if message.text.startswith('/'):
#         return

#     user_content = message.text.strip()
#     if not user_content:
#         await message.reply("Пожалуйста, введите текст запроса", parse_mode=ParseMode.MARKDOWN_V2)
#         return

#     # Получаем идентификатор пользователя для управления диалогом
#     user_id = message.from_user.id

#     # Если для этого пользователя ещё не создан поток, создаём новый
#     if user_id not in user_threads:
#         thread_id = await asyncio.get_running_loop().run_in_executor(None, create_thread)
#         user_threads[user_id] = thread_id
#         logging.info(f"Создан новый поток для пользователя {user_id}: {thread_id}")
#     else:
#         thread_id = user_threads[user_id]
#         logging.info(f"Используется существующий поток для пользователя {user_id}: {thread_id}")

#     loop = asyncio.get_running_loop()

#     # Вызываем блокирующую функцию AI_manager_message через run_in_executor
#     response = await loop.run_in_executor(None, AI_manager_message, thread_id, user_content)
#     if response is None:
#         await message.reply("Произошла ошибка при получении ответа\\.", parse_mode=ParseMode.MARKDOWN_V2)
#     else:
#         escaped_response = escape_markdown_v2(response)
#         await message.reply(escaped_response, parse_mode=ParseMode.MARKDOWN_V2)

# async def AI_manager_main():
#     logging.info("Бот запущен. Ожидание входящих сообщений и заказов.")
#     pool = None
#     try:
#         pool = await db_utils.init_db_pool()
#         logging.info(f"Пул БД для AI-менеджера открыт")
#         asyncio.create_task(process_order_queue())
#         await dp.start_polling(bot, handle_signals=False)
#     finally:
#         logging.info("Бот остановлен.")
#         if pool is not None:
#             await pool.close()
#             logging.info("Пул БД для AI-менеджера закрыт")