import json
import logging
from typing import Any, Dict

from src.database.db_connection import db_conn

class QueriesBotDatabase:
    def __init__(self, db = None) -> None:
        self.db = db_conn if db is None else db

    async def insert_bot_user_messages(self, user_id: str, user_message: json, response_assistant: json) -> None:
        """
        Добавляет данные в таблицу bot_user_messages.
        """
        try:
            user_message_json: str = json.dumps(user_message, ensure_ascii=False)
            response_assistant_json: str = json.dumps(response_assistant, ensure_ascii=False)
            query: str = '''
            INSERT INTO bots.bot_user_messages 
                (user_id, user_message, response_assistant)
            VALUES 
                ($1, $2::jsonb, $3::jsonb);
            '''
            await self.db.execute_query(query, (user_id, user_message_json, response_assistant_json))
            logging.debug(f"Запись в bot_user_messages для user_id={user_id} успешно добавлена")
        except Exception as e:
            logging.exception(f"Ошибка при добавлении сообщения пользователя: {e}")

    async def insert_bot_users(self, bot_id: str, user_id: str, user_name: str) -> None:
        """
        Добавляет данные в таблицу bot_users.
        """
        try:
            query: str = '''
            INSERT INTO bots.bot_users 
                (bot_id, user_id, user_name)
            VALUES 
                ($1, $2, $3)
            ON CONFLICT (bot_id, user_id) DO NOTHING;
            '''
            await self.db.execute_query(query, (bot_id, user_id, user_name))
            logging.debug(f"Запись в bot_users для bot_id={bot_id} и user_id={user_id} успешно добавлена")
        except Exception as e:
            logging.exception(f"Ошибка при вставке данных в bot_users: {e}")

    async def insert_bots(self, bot_id: str, bot_name: str, bot_service: str) -> None:
        """
        Добавляет данные в таблицу bots.
        Если запись с данным bot_id уже существует, обновляет поля bot_name и bot_service.
        """
        try:
            query: str = '''
                INSERT INTO bots.bots (bot_id, bot_name, bot_service)
                VALUES ($1, $2, $3)
                ON CONFLICT (bot_id) DO UPDATE SET
                    bot_name = EXCLUDED.bot_name,
                    bot_service = EXCLUDED.bot_service;
            '''
            await self.db.execute_query(query, (bot_id, bot_name, bot_service))
            logging.debug(f"Запись в bots для bot_id={bot_id} успешно добавлена/обновлена")
        except Exception as e:
            logging.exception(f"Ошибка при вставке/обновлении данных в bots: {e}")

    async def insert_bot_telegram_data(
        self,
        bot_id: str,
        telegram_token: str,
        telegram_personal_chat_id: str,
        telegram_group_id: str,
        telegram_channel_id: str
        ) -> None:
        """
        Добавляет и обновляет данные в таблице bot_telegram_data.
        """
        query: str = """
            INSERT INTO bots.bot_telegram_data (
                bot_id,
                telegram_token,
                telegram_personal_chat_id,
                telegram_group_id,
                telegram_channel_id
            )
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (bot_id) DO UPDATE SET
                telegram_token = EXCLUDED.telegram_token,
                telegram_personal_chat_id = EXCLUDED.telegram_personal_chat_id,
                telegram_group_id = EXCLUDED.telegram_group_id,
                telegram_channel_id = EXCLUDED.telegram_channel_id;
        """
        try:
            await self.db.execute_query(
                query,
                (bot_id, telegram_token, telegram_personal_chat_id, telegram_group_id, telegram_channel_id),
                fetch=False
            )
            logging.debug(f"Данные для bot_id {bot_id} успешно вставлены/обновлены в bot_telegram_data.")
        except Exception as e:
            logging.error(f"Ошибка при вставке данных для bot_id {bot_id}: {e}")

    async def get_bot_telegram_data(self, bot_id: str) -> Dict[str, Any]:
        """
        Извлекает данные из таблицы bot_telegram_data.
        """
        query: str = """
            SELECT telegram_token, telegram_personal_chat_id, telegram_group_id, telegram_channel_id
            FROM bots.bot_telegram_data
            WHERE bot_id = $1;
        """
        rows = await self.db.execute_query(query, (bot_id,), fetch=True)
        if not rows:
            raise ValueError(f"Настройки telegram_bot для bot_id: {bot_id} не найдены в базе данных")
        
        data: Dict[str, Any] = rows[0]
        if data.get("telegram_token") is None:
            raise ValueError(f"Обязательное поле telegram_token отсутствует для bot_id {bot_id}")
        
        if all(data.get(key) is None for key in ("telegram_personal_chat_id", "telegram_group_id", "telegram_channel_id")):
            raise ValueError(f"Хотя бы один из chat_id должен быть указан для bot_id {bot_id}")
        return data

# Создаем экземпляр класса
bot_db = QueriesBotDatabase()