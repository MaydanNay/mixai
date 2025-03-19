import logging

# Создание таблицы bots
CREATE_bots_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bots(
    bot_id text NOT NULL PRIMARY KEY,
    bot_name text,
    bot_service text,
    assistant_id text,
    crm text,
    crm_username text,
    crm_password text,
    accesstoken text,
    refreshtoken text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);
'''

# Создание таблицы bots
CREATE_bots_INDEX = '''
CREATE UNIQUE INDEX IF NOT EXISTS bots_bot_id_key ON bots.bots("bot_id");
'''

# Создание таблицы bot_users
CREATE_bot_users_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bot_users(
    bot_id text NOT NULL,
    user_id text NOT NULL,
    user_name text,
    thread_id text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT bot_users_bot_id_fkey FOREIGN key(bot_id) REFERENCES bots.bots(bot_id)
);
'''

# Создание уникального индекса для bot_users
CREATE_bot_users_INDEX ='''
CREATE UNIQUE INDEX IF NOT EXISTS bot_users_bot_user_unique ON bots.bot_users("bot_id", "user_id");
'''

# Создание таблицы bot_user_messages
CREATE_bot_user_messages_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bot_user_messages(
    bot_id text,
    user_id text NOT NULL,
    user_name text,
    thread_id text,
    user_message jsonb,
    response_assistant jsonb,
    created_at timestamp with time zone NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(user_id, created_at)
);
'''

# Создание триггер-функции для bot_user_messages
CREATE_bot_user_messages_FUNCTION_AND_TRIGGER = '''
CREATE OR REPLACE FUNCTION bots.bot_user_messages_duplicate()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
    SELECT bot_id, user_name, thread_id
      INTO NEW.bot_id, NEW.user_name, NEW.thread_id
      FROM bots.bot_users
     WHERE user_id = NEW.user_id
     ORDER BY created_at DESC
     LIMIT 1;
    RETURN NEW;
END;
$function$;
'''

# Создание триггера для bot_user_messages
DROP_bot_user_messages_TRIGGER = '''
DROP TRIGGER IF EXISTS trg_bot_user_messages_duplicate ON bots.bot_user_messages;
'''

# Создание триггера для bot_user_messages
CREATE_bot_user_messages_TRIGGER = '''
CREATE TRIGGER trg_bot_user_messages_duplicate 
BEFORE INSERT ON bots.bot_user_messages 
FOR EACH ROW EXECUTE FUNCTION bots.bot_user_messages_duplicate();
'''

# Создание таблицы bot_telegram_data
CREATE_bot_telegram_data_TABLE = '''
CREATE TABLE IF NOT EXISTS bots.bot_telegram_data(
    bot_id text NOT NULL,
    telegram_token text NOT NULL,
    telegram_personal_chat_id text,
    telegram_group_id text,
    telegram_channel_id text,
    PRIMARY KEY(bot_id),
    CONSTRAINT fk_bot_id FOREIGN key(bot_id) REFERENCES bots.bots(bot_id)
);
'''

async def setup_tables_bots(db_conn):
    """
    Создает таблицы в БД внутри схемы bots, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_bots_TABLE)
    await db_conn.execute_query(CREATE_bots_INDEX)

    await db_conn.execute_query(CREATE_bot_users_TABLE)
    await db_conn.execute_query(CREATE_bot_users_INDEX)

    await db_conn.execute_query(CREATE_bot_user_messages_TABLE)
    await db_conn.execute_query(CREATE_bot_user_messages_FUNCTION_AND_TRIGGER)
    await db_conn.execute_query(DROP_bot_user_messages_TRIGGER)
    await db_conn.execute_query(CREATE_bot_user_messages_TRIGGER)


    await db_conn.execute_query(CREATE_bot_telegram_data_TABLE)
    logging.debug(f'Все таблицы в схеме "bots" успешно созданы.')
