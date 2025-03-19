import os
import logging
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query

from database.db_queries_bot import bot_db
from src.bot.sendpulse.bot_service.whatsapp_service import whatsapp_service
from src.bot.sendpulse.bot_service.instagram_service import instagram_service
from src.bot.services.user_message_handler import UserMessageHandler, process_callback

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
bot_handlers = {}

# Инициализация секретоного токена
SECRET_TOKEN = os.getenv('SECRET_TOKEN')

async def get_bot_handler(bot_id: str) -> UserMessageHandler:
    """
    Получает или создаёт обработчик сообщений для указанного bot_id.

    Если для данного bot_id ещё не создан обработчик, функция:
      - Инициализирует новый экземпляр UserMessageHandler с параметрами:
          - batch_timeout=7 — время ожидания для пакетной обработки сообщений.
          - process_callback — функция обратного вызова для обработки сообщений.
      - Асинхронно запускает обработчик с помощью метода start().
      - Сохраняет созданный обработчик в глобальном словаре bot_handlers.

    Если обработчик уже существует, функция сразу возвращает его.
    """
    if bot_id not in bot_handlers:
        handler = UserMessageHandler(bot_id, batch_timeout=7, process_callback=process_callback)
        await handler.start()
        bot_handlers[bot_id] = handler
    return bot_handlers[bot_id]

async def save_db(bot_id, bot_name, bot_service, user_id, user_name):
    """
    Функция для сохранения данных в БД bots и bot_users.
    """
    try:
        # query = QueriesBotDatabase()
        await bot_db.insert_bots(bot_id, bot_name, bot_service)
    except Exception as db_err:
        logging.error(f"Ошибка сохранения данных бота: {db_err}")
    try:
        await bot_db.insert_bot_users(bot_id, user_id, user_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")

def webhook(router: APIRouter):
    @router.post('/webhook')
    async def webhook(request: Request, background_tasks: BackgroundTasks, token: str = Query(...)):
        """
        Обработчик вебхука для получения данных.
        """
        # Проверка секретного токена из заголовка
        if token != SECRET_TOKEN:
            logging.error("Неверный секретный токен")
            return JSONResponse(
                status_code=401,
                content={"status": "error", "message": "Неверный секретный токен"}
            )
        try:
            data = await request.json()
        except Exception as json_err:
            logging.error(f"Ошибка при разборе JSON: {json_err}")
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "Неверный формат JSON"}
            )
        if not isinstance(data, list) or not data or 'bot' not in data[0]:
            logging.error("Некорректные данные: ожидается список с элементом, содержащим ключ 'bot'.")
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "Некорректные данные"}
            )
        
        # Получаем данные из запроса (ожидается список, первый элемент которого словарь)
        entry = data[0]
        if not isinstance(entry, dict):
            logging.error("Элемент списка 'data' должен быть словарём.")
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "Неверный формат данных"}
            )

        # Извлекаем данные бота
        bot_info = entry.get('bot', {})
        bot_id = bot_info.get('id')
        bot_name = bot_info.get('name')
        bot_service = entry.get('service')
        if not bot_id or not bot_name or not bot_service:
            logging.error("Не хватает данных для обработки запроса: bot_id, bot_name или bot_service отсутствуют.")
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "Недостаточно данных для обработки запроса"}
            )

        # Определяем канал связи
        service_handlers = {
            "instagram": instagram_service,
            "whatsapp": whatsapp_service,
        }

        if bot_service not in service_handlers:
            error_msg = f"Неизвестный сервис: {bot_service}"
            logging.error(error_msg)
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": error_msg}
            )

        handler_service = service_handlers[bot_service]
        try:
            (user_id, user_name, user_text_message, user_audio_transcription,
             user_url_image, user_url_share, user_url_story, user_message_id
            ) = handler_service(entry, bot_service)
        except Exception as handler_err:
            logging.error(f"Ошибка обработки данных сервисом {bot_service}: {handler_err}")
            return JSONResponse(
                status_code=500,
                content={"status": "error", "message": f"Ошибка обработки данных: {handler_err}"}
            )

        # Сохраняем данные в БД bots и bot_users
        background_tasks.add_task(save_db, bot_id, bot_name, bot_service, user_id, user_name)

        # Получаем или создаем обработчик для данного bot_id и добавляем сообщение
        try:
            bot_handler = await get_bot_handler(bot_id)
            await bot_handler.add_message(
                user_id, user_text_message, user_audio_transcription, 
                user_url_image, user_url_share, user_url_story, user_message_id
            )
        except Exception as add_msg_err:
            logging.error(f"Ошибка при добавлении сообщения в пакет: {add_msg_err}")
            return JSONResponse(
                status_code=500,
                content={"status": "error", "message": "Ошибка добавления сообщения"}
            )
        return JSONResponse(
            status_code=200,
            content={"status": "success", "message": "Сообщение добавлено в пакет"}
        )