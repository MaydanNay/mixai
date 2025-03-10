import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from services.UserMessageHandler import user_message_handler
from APIs.SendPulse.bot_service.instagram_service import instagram_service
from APIs.SendPulse.bot_service.whatsapp_service import whatsapp_service
from database.db_utils import insert_bots, insert_bot_users
import asyncio
import config

def init_routes(app: FastAPI):
    @app.post('/webhook')
    async def webhook(request: Request):
        """
        Обработчик вебхука для получения данных (боты, пользователи, сообщения и тд.).
        """
        # Получаем данные из запроса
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

        # Сохраняем настройки и данные бота
        try:
            config.set_bot_id(bot_id)
            await insert_bots(bot_id, bot_name, bot_service)
        except Exception as db_err:
            logging.error(f"Ошибка сохранения данных бота: {db_err}")
            return JSONResponse(
                status_code=500,
                content={"status": "error", "message": "Ошибка сохранения данных бота"}
            )

        # Определяем обработчик в зависимости от сервиса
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

        handler = service_handlers[bot_service]
        # Обрабатываем данные с помощью соответствующего обработчика для мессенджера
        try:
            (user_id, user_name, user_text, user_audio_transcription,
             user_image, user_share, user_story, user_message_id) = handler(entry, bot_service)
        except Exception as handler_err:
            logging.error(f"Ошибка обработки данных сервисом {bot_service}: {handler_err}")
            return JSONResponse(
                status_code=500,
                content={"status": "error", "message": f"Ошибка обработки данных: {handler_err}"}
            )

        # Сохраняем данные пользователя в базе данных bot_users
        try:
            asyncio.create_task(insert_bot_users(bot_id, user_id, user_name))
        except Exception as bg_task_err:
            logging.error(f"Ошибка при создании фоновой задачи для insert_bot_users: {bg_task_err}")

        # Добавляем сообщение в пакет для объединения сообщений от одного пользователя
        try:
            await user_message_handler.add_message(
                user_id, user_text, user_audio_transcription, user_image,
                user_share, user_story, user_message_id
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
