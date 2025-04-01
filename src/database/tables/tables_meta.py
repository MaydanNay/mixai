import logging

# Создание таблицы instagram_business для хранения токенов Instagram
CREATE_instagram_business_TABLE = """
CREATE TABLE IF NOT EXISTS meta.instagram_business (
    id SERIAL PRIMARY KEY,
    webhook_instagram_id TEXT,
    auth_instagram_id TEXT UNIQUE,
    business_name TEXT,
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
    await db_conn.execute_query(CREATE_instagram_business_TABLE)

    logging.debug(f'Все таблицы в схеме "meta" успешно созданы.')