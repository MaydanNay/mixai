import logging

# Создание таблицы bots
CREATE_bots_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bots(
    business_id text,
    business_name text,
    bot_id text NOT NULL PRIMARY KEY,
    bot_service text,
    assistant_id text,
    assistant_name text,
    assistant_style text,
    assistant_model text,
    instructions_assistant text,
    crm text,
    bot_access_token text,
    bot_refresh_token text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);
'''

# # Создание таблицы bots
# CREATE_bots_INDEX = '''
# CREATE UNIQUE INDEX IF NOT EXISTS bots_bot_id_key ON bots.bots("bot_id");
# '''

# # Создание таблицы bot_customers
# CREATE_bot_customers_TABLE = '''
# CREATE TABLE IF NOT EXISTS bots.bot_customers(
#     business_id text,
#     business_name text,
#     bot_id text NOT NULL,
#     bot_name text,
#     customer_id text NOT NULL,
#     customer_name text,
#     thread_id text,
#     created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
#     updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
#     CONSTRAINT bot_users_bot_id_fkey FOREIGN key(bot_id) REFERENCES bots.bots(bot_id)
# );
# '''

# Создание таблицы bot_customers
CREATE_bot_customers_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bot_customers(
    business_id text,
    business_name text,
    bot_id text NOT NULL,
    bot_name text,
    customer_id text NOT NULL,
    customer_name text,
    thread_id text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
);
'''

# Создание уникального индекса для bot_customers
CREATE_bot_customers_INDEX ='''
CREATE UNIQUE INDEX IF NOT EXISTS bot_customers_bot_customer_unique ON bots.bot_customers("bot_id", "customer_id");
'''

# Создание таблицы bot_customer_messages
CREATE_bot_customer_messages_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bot_customer_messages(
    business_id text,
    business_name text,
    bot_id text,
    bot_name text,
    customer_id text NOT NULL,
    customer_name text,
    customer_message jsonb,
    assistant_response jsonb,
    thread_id text,
    created_at timestamp with time zone NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(customer_id, created_at)
);
'''

# # Создание триггер-функции для bot_customer_messages
# CREATE_bot_customer_messages_FUNCTION_AND_TRIGGER = '''
# CREATE OR REPLACE FUNCTION bots.bot_customer_messages_duplicate()
#  RETURNS trigger
#  LANGUAGE plpgsql
# AS $function$
# BEGIN
#     SELECT bot_id, customer_name, thread_id
#       INTO NEW.bot_id, NEW.customer_name, NEW.thread_id
#       FROM bots.bot_customers
#      WHERE customer_id = NEW.customer_id
#      ORDER BY created_at DESC
#      LIMIT 1;
#     RETURN NEW;
# END;
# $function$;
# '''

# # Создание триггера для bot_customer_messages
# DROP_bot_customer_messages_TRIGGER = '''
# DROP TRIGGER IF EXISTS trg_bot_customer_messages_duplicate ON bots.bot_customer_messages;
# '''

# # Создание триггера для bot_customer_messages
# CREATE_bot_customer_messages_TRIGGER = '''
# CREATE TRIGGER trg_bot_customer_messages_duplicate 
# BEFORE INSERT ON bots.bot_customer_messages 
# FOR EACH ROW EXECUTE FUNCTION bots.bot_customer_messages_duplicate();
# '''

# Создание таблицы bot_crm
CREATE_bot_crm_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bot_crm(
    business_id text UNIQUE,
    business_name text,
    bot_id text NOT NULL PRIMARY KEY,
    bot_name text,
    crm text,
    crm_username text,
    crm_password text,
    crm_accesstoken text,
    crm_refreshtoken text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);
'''

async def setup_tables_bots(db_conn):
    """
    Создает таблицы в БД внутри схемы bots, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_bots_TABLE)
    # await db_conn.execute_query(CREATE_bots_INDEX)

    await db_conn.execute_query(CREATE_bot_customers_TABLE)
    await db_conn.execute_query(CREATE_bot_customers_INDEX)

    await db_conn.execute_query(CREATE_bot_customer_messages_TABLE)
    # await db_conn.execute_query(CREATE_bot_customer_messages_FUNCTION_AND_TRIGGER)
    # await db_conn.execute_query(DROP_bot_customer_messages_TRIGGER)
    # await db_conn.execute_query(CREATE_bot_customer_messages_TRIGGER)

    await db_conn.execute_query(CREATE_bot_crm_TABLE)
    logging.debug(f'Все таблицы в схеме "bots" успешно созданы.')
