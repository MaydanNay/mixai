from src.database.db_connection import db_conn
from src.database.tables.tables_role import setup_tables_role
from src.database.tables.tables_auth import setup_tables_auth
from src.database.tables.tables_bots import setup_tables_bots
from src.database.tables.tables_chats import setup_tables_chats
from src.database.tables.tables_mxr import setup_tables_mixlink
from src.database.tables.tables_services import setup_tables_services
from src.database.tables.tables_pasiflora import setup_tables_pasiflora

from src.database.tables.tables_contacts import setup_tables_contacts

async def init_db():
    """Создает схемы и таблицы"""
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS mxr;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS auth;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS bots;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS role;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS chats;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS agents;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS services;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS pasiflora;", fetch=False)

    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS contacts;", fetch=False)

    # Создаем таблицы
    await setup_tables_auth(db_conn)
    await setup_tables_role(db_conn)
    await setup_tables_bots(db_conn)
    await setup_tables_chats(db_conn)
    await setup_tables_mixlink(db_conn)
    await setup_tables_services(db_conn)
    await setup_tables_pasiflora(db_conn)

    await setup_tables_contacts(db_conn)