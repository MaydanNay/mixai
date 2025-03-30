import logging

CREATE_managers_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.managers (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20),
    user_id TEXT NOT NULL UNIQUE,
    username VARCHAR(255),
    full_name VARCHAR(255),
    phone VARCHAR(20) UNIQUE,
    email VARCHAR(255),
    password TEXT,
    city VARCHAR(100),
    birthdate DATE,
    cover_image_path TEXT,
    avatar_image_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

ALTER_managers_TABLE = """
ALTER TABLE managers_and_businesses.managers
ALTER COLUMN role SET DEFAULT 'manager';
"""

CREATE_businesses_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.businesses (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20),
    manager TEXT,
    user_id TEXT NOT NULL UNIQUE,
    username VARCHAR(255),
    full_name VARCHAR(255),
    phone VARCHAR(20) UNIQUE,
    email VARCHAR(255),
    password TEXT,
    city VARCHAR(100),
    cover_image_path TEXT,
    avatar_image_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

ALTER_businesses_TABLE = """
ALTER TABLE managers_and_businesses.businesses
ALTER COLUMN role SET DEFAULT 'business';
"""

async def setup_tables_managers_and_businesses(db_conn):
    """
    Создает таблицы в БД внутри схемы managers, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_managers_TABLE)
    await db_conn.execute_query(CREATE_businesses_TABLE)
    await db_conn.execute_query(ALTER_managers_TABLE)
    await db_conn.execute_query(ALTER_businesses_TABLE)

    logging.debug(f'Все таблицы в схеме "managers_and_businesses" успешно созданы.')
