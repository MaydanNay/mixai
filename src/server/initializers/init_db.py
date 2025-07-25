from src.database.db_connection import db_conn
from src.database.tables.tables_auth import setup_tables_auth
from src.database.tables.tables_bots import setup_tables_bots
from src.database.tables.tables_mixlink import setup_tables_mixlink
from src.database.tables.tables_services import setup_tables_services
from src.database.tables.tables_pasiflora import setup_tables_pasiflora
from src.database.tables.tables_managers_and_business import setup_tables_managers_and_businesses

async def init_db():
    """Создает схемы и таблицы"""
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS mxr;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS auth;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS bots;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS services;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS pasiflora;", fetch=False)
    await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS managers_and_businesses;", fetch=False)

    # Создаем таблицы
    await setup_tables_auth(db_conn)
    await setup_tables_bots(db_conn)
    await setup_tables_mixlink(db_conn)
    await setup_tables_services(db_conn)
    await setup_tables_pasiflora(db_conn)
    await setup_tables_managers_and_businesses(db_conn)