import logging

# Создание таблицы bot_crm
CREATE_bot_crm_TABLE = '''
    CREATE TABLE IF NOT EXISTS services.bot_crm(
        business_id text UNIQUE,
        business_name text,
        agent_id text NOT NULL PRIMARY KEY,
        agent_name text,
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
        agent_id TEXT,
        instagram_id SERIAL PRIMARY KEY,
        webhook_instagram_id TEXT,
        auth_instagram_id TEXT UNIQUE,
        instagram_access_token TEXT NOT NULL,
        instagram_refresh_token TEXT,
        instagram_expires_at TIMESTAMPTZ NOT NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
"""


# Создание таблицы whatsapp_business
CREATE_whatsapp_business_TABLE = """
    CREATE TABLE IF NOT EXISTS services.whatsapp_business (
        business_id TEXT,
        business_name TEXT,
        agent_id TEXT,
        waba_id BIGSERIAL PRIMARY KEY,
        waba_phone_id TEXT,
        waba_phone_number_id TEXT,
        waba_phone_number TEXT,
        waba_business_id TEXT,
        waba_access_token TEXT,
        waba_expires_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
"""

# Создание таблицы bot_telegram
CREATE_bot_telegram_TABLE = '''
    CREATE TABLE IF NOT EXISTS services.bot_telegram(
        business_id text NOT NULL,
        business_name text,
        agent_id text NOT NULL PRIMARY KEY,
        agent_name text,
        agent_service text,
        telegram_token text NOT NULL,
        telegram_personal_chat_id text,
        telegram_group_id text,
        telegram_channel_id text,
        CONSTRAINT fk_agent_id FOREIGN key(agent_id) REFERENCES bots.agent_configs(agent_id)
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