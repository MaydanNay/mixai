import asyncpg
import asyncio
import os
import logging
import json
from dotenv import load_dotenv

load_dotenv('.env', override=True)

DB_SETTINGS = {
    'database': os.getenv('DB_NAME'),
    'user': os.getenv('DB_USER'),
    'password': os.getenv('DB_PASSWORD'),
    'host': os.getenv('DB_HOST'),
    'port': os.getenv('DB_PORT')
}

# Храним пулы для каждого event loop отдельно
_pools: dict[asyncio.AbstractEventLoop, asyncpg.Pool] = {}

async def init_db_pool() -> asyncpg.Pool:
    loop = asyncio.get_running_loop()
    if loop not in _pools:
        try:
            logging.info("Попытка создать пул соединений к базе данных для event loop %s", loop)
            _pools[loop] = await asyncpg.create_pool(
                database=DB_SETTINGS['database'],
                user=DB_SETTINGS['user'],
                password=DB_SETTINGS['password'],
                host=DB_SETTINGS['host'],
                port=DB_SETTINGS['port']
            )
        except Exception as e:
            logging.exception("Ошибка при создании пула соединений: %s", e)
            raise
    return _pools[loop]

# Асинхронная функция для выполнения SQL-запросов с asyncpg
async def execute_query(query, params=None, fetch=True):
    try:
        # Устанавливаем соединение с БД
        conn = await asyncpg.connect(**DB_SETTINGS)
        await conn.execute('SET search_path TO bot_data;')
        try:
            if fetch:
                # Если нужны данные, используем fetch
                result = await conn.fetch(query, *params) if params else await conn.fetch(query)
                return result
            else:
                # Выполнение запроса без возврата данных
                await conn.execute(query, *params) if params else await conn.execute(query)
        finally:
            # Закрываем соединение
            await conn.close()
    except Exception as e:
        logging.exception(f"Ошибка базы данных: {e}")
        raise e

# Асинхронная функция для вставки данных в таблицу bot_user_messages 
async def insert_bot_user_messages(user_id, user_message, response_assistant):
    try:
        # Преобразуем данные в JSON-строку
        user_message_json = json.dumps(user_message, ensure_ascii=False)
        response_assistant_json = json.dumps(response_assistant, ensure_ascii=False)
        query = '''
        INSERT INTO bot_user_messages 
            (user_id, user_message, response_assistant)
        VALUES 
            ($1, $2::jsonb, $3::jsonb);
        '''
        await execute_query(query, (user_id, user_message_json, response_assistant_json))
        logging.info(f"Запись в bot_user_messages для user_id={user_id} успешно добавлена")
    except Exception as e:
        logging.exception(f"Ошибка при добавлении сообщения пользователя: {e}")

# Асинхронная функция для вставки данных в таблицу bot_users
async def insert_bot_users(bot_id, user_id, user_name):
    try:
        query = '''
        INSERT INTO bot_users 
            (bot_id, user_id, user_name)
        VALUES 
            ($1, $2, $3)
        ON CONFLICT (bot_id, user_id) DO NOTHING;
        '''
        await execute_query(query, (bot_id, user_id, user_name))
        logging.info(f"Запись в bot_users для bot_id={bot_id} и user_id={user_id} успешно добавлена")
    except Exception as e:
        logging.exception(f"Ошибка при вставке данных в bot_users: {e}")

# Асинхронная функция для вставки данных в таблицу bots
async def insert_bots(bot_id, bot_name, bot_service):
    try:
        query = '''
        INSERT INTO bots 
            (bot_id, bot_name, bot_service)
        VALUES 
            ($1, $2, $3)
        ON CONFLICT (bot_id) DO NOTHING;
        '''
        await execute_query(query, (bot_id, bot_name, bot_service))
        logging.info(f"Запись в bots для bot_id={bot_id} успешно добавлена")
    except Exception as e:
        logging.exception(f"Ошибка при вставке данных в bots: {e}")
