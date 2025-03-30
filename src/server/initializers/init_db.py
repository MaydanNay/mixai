import logging

from src.database.db_connection import db_conn
from src.database.tables.tables_meta import setup_tables_meta
from src.database.tables.tables_bots import setup_tables_bots
from src.database.tables.tables_pasiflora import setup_tables_pasiflora
from src.database.tables.tables_managers_and_business import setup_tables_managers_and_businesses

async def init_db():
# Создаем схемы, если их нет
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS bots;", fetch=False)
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS meta;", fetch=False)
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS pasiflora;", fetch=False)
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS managers_and_businesses;", fetch=False)

        # Создаем таблицы
        await setup_tables_meta(db_conn)
        await setup_tables_bots(db_conn)
        await setup_tables_pasiflora(db_conn)
        await setup_tables_managers_and_businesses(db_conn)
        logging.debug("Таблицы успешно созданы.")
