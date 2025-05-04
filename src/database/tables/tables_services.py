import logging

# Создание таблицы bot_crm
CREATE_bot_crm_TABLE = '''
    CREATE TABLE IF NOT EXISTS services.bot_crm(
        business_id text UNIQUE,
        business_name text,
        bot_id text NOT NULL PRIMARY KEY,
        bot_name text,
        crm text,
        crm_username text,
        crm_password text,
        crm_access_token text,
        crm_refresh_token text,
        created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
        updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
    );
'''

# Создание таблицы instagram_business
CREATE_instagram_business_TABLE = """
    CREATE TABLE IF NOT EXISTS services.instagram_business (
        business_id TEXT,
        business_name TEXT,
        instagram_id SERIAL PRIMARY KEY,
        webhook_instagram_id TEXT,
        auth_instagram_id TEXT UNIQUE,
        instagram_access_token TEXT NOT NULL,
        instagram_refresh_token TEXT,
        instagram_expires_in TIMESTAMPTZ NOT NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
"""

# Создание таблицы whatsapp_business
CREATE_whatsapp_business_TABLE = """
    CREATE TABLE IF NOT EXISTS services.whatsapp_business (
        business_id TEXT,
        business_name TEXT,
        whatsapp_id BIGSERIAL PRIMARY KEY,
        phone_number_id TEXT,
        whatsapp_business_id TEXT,
        auth_whatsapp_id TEXT UNIQUE,
        whatsapp_access_token TEXT NOT NULL,
        whatsapp_expires_at TIMESTAMPTZ NOT NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
"""

# Создание таблицы bot_telegram
CREATE_bot_telegram_TABLE = '''
    CREATE TABLE IF NOT EXISTS services.bot_telegram(
        business_id text NOT NULL,
        business_name text,
        bot_id text NOT NULL PRIMARY KEY,
        bot_name text,
        bot_service text,
        telegram_token text NOT NULL,
        telegram_personal_chat_id text,
        telegram_group_id text,
        telegram_channel_id text,
        CONSTRAINT fk_bot_id FOREIGN key(bot_id) REFERENCES bots.bots(bot_id)
    );
'''

async def setup_tables_services(db_conn):
    """Создает таблицы в БД внутри схемы services, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_bot_crm_TABLE)
    await db_conn.execute_query(CREATE_bot_telegram_TABLE)
    await db_conn.execute_query(CREATE_instagram_business_TABLE)
    await db_conn.execute_query(CREATE_whatsapp_business_TABLE)

    logging.debug(f'Все таблицы в схеме "services" успешно созданы.')