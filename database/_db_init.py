import logging

from database.db_connection import db_conn
from database.tables.tables_bots import setup_tables_bots
from database.tables.tables_managers import setup_tables_managers
from database.tables.tables_pasiflora import setup_tables_pasiflora

async def init_db():
        # Создаем схемы, если их нет
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS bots;", fetch=False)
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS managers;", fetch=False)
        await db_conn.execute_query("CREATE SCHEMA IF NOT EXISTS pasiflora;", fetch=False)

        # Создаем таблицы
        await setup_tables_bots(db_conn)
        await setup_tables_managers(db_conn)
        await setup_tables_pasiflora(db_conn)
        logging.debug("Таблицы успешно созданы.")
