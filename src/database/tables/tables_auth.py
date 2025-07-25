import logging

CREATE_refresh_tokens_TABLE = """
    CREATE TABLE IF NOT EXISTS auth.refresh_tokens (
        jti VARCHAR(255) PRIMARY KEY,
        user_id UUID NOT NULL,
        role VARCHAR(20) NOT NULL,
        issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL,
        revoked BOOLEAN NOT NULL DEFAULT FALSE
    );
"""
# -- При единой таблице users (например, businesses):
ALTER_refresh_tokens_TABLE = """
    ALTER TABLE auth.refresh_tokens
    ADD CONSTRAINT fk_refresh_user
    FOREIGN KEY (user_id)
    REFERENCES managers_and_businesses.businesses(business_id);
"""

CREATE_reset_tokens_TABLE = """
    CREATE TABLE IF NOT EXISTS auth.password_reset_tokens (
        user_phone TEXT NOT NULL,
        token_hash CHAR(64) NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL,
        PRIMARY KEY (user_phone, token_hash)
    );
"""

async def setup_tables_auth(db_conn):
    """Создает таблицы в БД внутри схемы managers, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_refresh_tokens_TABLE)
    await db_conn.execute_query(CREATE_reset_tokens_TABLE)

    logging.debug(f'Все таблицы в схеме "managers_and_businesses" успешно созданы.')
