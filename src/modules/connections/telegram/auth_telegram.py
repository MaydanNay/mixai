import logging

from src.database.db_queries_bot import bot_db

async def bot_config(bot_id: str):
    """
    Извлекает настройки telegram бота по bot_id из БД.
    """
    try:
        bot_telegram_data = await bot_db.get_bot_telegram_data(bot_id)
        bot_token = bot_telegram_data.get("telegram_token")
        personal_id = bot_telegram_data.get("telegram_personal_chat_id")
        group_id = bot_telegram_data.get("telegram_group_id")
        channel_id = bot_telegram_data.get("telegram_channel_id")
        
        # Преобразуем идентификаторы в целые числа, если они заданы
        personal_id = int(personal_id) if personal_id is not None else None
        group_id = int(group_id) if group_id is not None else None
        channel_id = int(channel_id) if channel_id is not None else None

        # Логирование успешного получения данных
        logging.debug(f"Конфигурация для bot_id {bot_id} успешно получена")
        return bot_token, personal_id, group_id, channel_id
    except Exception as e:
        logging.error(f"Ошибка при получении конфигурации для bot_id {bot_id}: {e}")
        raise
