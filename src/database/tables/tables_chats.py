# Создание таблицы contacts
CREATE_contacts_TABLE = '''
    CREATE TABLE IF NOT EXISTS chats.contacts(
        id SERIAL PRIMARY KEY,
        user_id text,
        user_name text,
        service text,
        access_token text,
        phone_id text,
        contact_id text NOT NULL,
        contact_name text,
        contact_avatar text,
        thread_id text,
        contact_message jsonb,
        user_response jsonb,
        created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
        updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP
    );
'''
# Создание таблицы contact_messages
CREATE_contact_messages_TABLE = '''
    CREATE TABLE IF NOT EXISTS chats.contact_messages(
        user_id text,
        user_name text,
        service text,
        contact_id text NOT NULL,
        contact_name text,
        contact_message jsonb,
        user_response jsonb,
        thread_id text,
        created_at timestamp with time zone NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(contact_id, created_at)
    );
'''

async def setup_tables_chats(db_conn):
    """Создает таблицы в БД внутри схемы chats, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_contacts_TABLE)
    await db_conn.execute_query(CREATE_contact_messages_TABLE)