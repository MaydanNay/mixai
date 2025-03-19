import logging

CREATE_managers_TABLE = """
CREATE TABLE IF NOT EXISTS managers.managers (
    id SERIAL PRIMARY KEY,
    token VARCHAR(255) NOT NULL UNIQUE,
    username VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    city VARCHAR(50) NOT NULL
);
"""

async def setup_tables_managers(db_conn):
    """
    Создает таблицы в БД внутри схемы managers, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_managers_TABLE)
    logging.debug(f'Все таблицы в схеме "managers" успешно созданы.')