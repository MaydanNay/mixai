import logging

CREATE_managers_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.managers (
    id SERIAL PRIMARY KEY,
    token TEXT NOT NULL,
    role VARCHAR(20) NOT NULL,
    username VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL,
    password TEXT NOT NULL
);
"""

CREATE_businesses_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.businesses (
    id SERIAL PRIMARY KEY,
    manager TEXT,
    token TEXT NOT NULL,
    role VARCHAR(20) NOT NULL,
    username VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL,
    password TEXT NOT NULL
);
"""

CREATE_business_profiles_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.business_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE,
    business_name VARCHAR(255),
    full_name VARCHAR(255),
    phone_number VARCHAR(20),
    email VARCHAR(255),
    city VARCHAR(100),
    cover_image_path TEXT,
    avatar_image_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

CREATE_managers_profiles_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.managers_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE,
    nickname VARCHAR(255),
    full_name VARCHAR(255),
    phone_number VARCHAR(20),
    email VARCHAR(255),
    city VARCHAR(100),
    birthdate DATE,
    cover_image_path TEXT,
    avatar_image_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

async def setup_tables_managers_and_businesses(db_conn):
    """
    Создает таблицы в БД внутри схемы managers, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_businesses_TABLE)
    await db_conn.execute_query(CREATE_managers_TABLE)
    await db_conn.execute_query(CREATE_business_profiles_TABLE)
    await db_conn.execute_query(CREATE_managers_profiles_TABLE)

    logging.debug(f'Все таблицы в схеме "managers_and_businesses" успешно созданы.')
