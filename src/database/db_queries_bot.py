import json
import logging
from typing import Any, Dict

from src.database.db_connection import db_conn


class QueriesBotDatabase:
    def __init__(self, db = None) -> None:
        self.db = db_conn if db is None else db

    async def insert_bot_customer_messages(self, bot_id: str, customer_id: str, customer_message: json, assistant_response: json) -> None:
        """Добавляет данные в таблицу bot_customer_messages.
        """
        try:
            customer_message_json: str = json.dumps(customer_message, ensure_ascii=False)
            assistant_response_json: str = json.dumps(assistant_response, ensure_ascii=False)
            query: str = '''
                INSERT INTO bots.bot_customer_messages 
                    (bot_id, customer_id, customer_message, assistant_response)
                VALUES 
                    ($1, $2, $3::jsonb, $4::jsonb);
            '''
            await self.db.execute_query(query, (bot_id, customer_id, customer_message_json, assistant_response_json))
            logging.debug(f"Запись в bot_customer_messages для customer_id={customer_id} успешно добавлена")
        except Exception as e:
            logging.exception(f"Ошибка при добавлении сообщения пользователя: {e}")


    async def get_bot_customer_messages(self, bot_id: str, customer_id: str) -> list[dict]:
        """Извлекает данные из таблицы bot_customer_messages.
        """
        try:
            query: str = '''
                SELECT bot_id, customer_id, customer_message, assistant_response 
                FROM bots.bot_customer_messages
                WHERE bot_id = $1 AND customer_id = $2
                ORDER BY created_at;
            '''
            rows = await self.db.execute_query(query, (bot_id, customer_id,), fetch=True)
            
            # Преобразуем asyncpg.Record в словари
            return [dict(row) for row in rows] or []
        except Exception as e:
            logging.exception(f"Ошибка при добавлении сообщения пользователя: {e}")

    async def insert_bot_customers(self, bot_id: str, customer_id: str, customer_name: str) -> None:
        """
        Добавляет данные в таблицу bot_customers.
        """
        try:
            query: str = '''
            INSERT INTO bots.bot_customers 
                (bot_id, customer_id, customer_name)
            VALUES 
                ($1, $2, $3)
            ON CONFLICT (bot_id, customer_id) DO NOTHING;
            '''
            await self.db.execute_query(query, (bot_id, customer_id, customer_name))
            logging.debug(f"Запись в bot_customers для bot_id={bot_id} и customer_id={customer_id} успешно добавлена")
        except Exception as e:
            logging.exception(f"Ошибка при вставке данных в bot_customers: {e}")

    async def insert_bots(self, bot_id: str, assistant_name: str, bot_service: str) -> None:
        """
        Добавляет данные в таблицу bots.
        Если запись с данным bot_id уже существует, обновляет поля assistant_name и bot_service.
        """
        try:
            query: str = '''
                INSERT INTO bots.bots (bot_id, assistant_name, bot_service)
                VALUES ($1, $2, $3)
                ON CONFLICT (bot_id) DO UPDATE SET
                    assistant_name = EXCLUDED.assistant_name,
                    bot_service = EXCLUDED.bot_service;
            '''
            await self.db.execute_query(query, (bot_id, assistant_name, bot_service))
            logging.debug(f"Запись в bots для bot_id={bot_id} успешно добавлена/обновлена")
        except Exception as e:
            logging.exception(f"Ошибка при вставке/обновлении данных в bots: {e}")

    async def insert_bot_telegram(
        self,
        bot_id: str,
        telegram_token: str,
        telegram_personal_chat_id: str,
        telegram_group_id: str,
        telegram_channel_id: str
        ) -> None:
        """
        Добавляет и обновляет данные в таблице bot_telegram.
        """
        query: str = """
            INSERT INTO services.bot_telegram(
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
            logging.debug(f"Данные для bot_id {bot_id} успешно вставлены/обновлены в bot_telegram.")
        except Exception as e:
            logging.error(f"Ошибка при вставке данных для bot_id {bot_id}: {e}")

    async def get_bot_telegram(self, bot_id: str) -> Dict[str, Any]:
        """
        Извлекает данные из таблицы bot_telegram.
        """
        query: str = """
            SELECT telegram_token, telegram_personal_chat_id, telegram_group_id, telegram_channel_id
            from services.services.bot_telegram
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