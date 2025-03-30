import logging

# Создание таблицы instagram_tokens для хранения токенов Instagram (auth_instagram)
CREATE_instagram_tokens_TABLE = """
CREATE TABLE IF NOT EXISTS meta.instagram_tokens (
    id SERIAL PRIMARY KEY,
    user_id TEXT UNIQUE,
    instagram_user_id VARCHAR(255) UNIQUE,
    access_token TEXT NOT NULL,
    long_lived_access_token TEXT,
    expires_in INTEGER,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
"""

async def setup_tables_meta(db_conn):
    """
    Создает таблицы в БД внутри схемы meta, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_instagram_tokens_TABLE)

    logging.debug(f'Все таблицы в схеме "meta" успешно созданы.')