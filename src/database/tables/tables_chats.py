import logging

CREATE_user_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_clients.users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password TEXT NOT NULL,
    bot_id TEXT
);
"""

CREATE_messages_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_clients.messages (
    id SERIAL PRIMARY KEY,
    chat_id VARCHAR(255),
    phone VARCHAR(20),
    message TEXT,
    sender VARCHAR(255),
    last_message_datetime TIMESTAMP,
    bot_id TEXT
);
"""

CREATE_chats_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_clients.chats (
    id SERIAL PRIMARY KEY,
    chat_id VARCHAR(255) UNIQUE,
    phone VARCHAR(20),
    last_message TEXT,
    last_message_datetime TIMESTAMP,
    bot_id TEXT
);
"""

async def setup_tables_managers(db_conn):
    """
    Создает таблицы в БД внутри схемы managers, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_user_TABLE)
    await db_conn.execute_query(CREATE_chats_TABLE)
    await db_conn.execute_query(CREATE_messages_TABLE)

    logging.debug(f'Все таблицы в схеме "chats" успешно созданы.')
