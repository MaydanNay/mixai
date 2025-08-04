import logging

CREATE_refresh_tokens_TABLE = """
    CREATE TABLE IF NOT EXISTS auth.refresh_tokens (
        jti VARCHAR(255) PRIMARY KEY,
        user_id UUID NOT NULL,
        role VARCHAR(20) NOT NULL,
        issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL,
        revoked BOOLEAN NOT NULL DEFAULT FALSE,

        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
"""
# -- При единой таблице users:
ALTER_refresh_tokens_TABLE = """
    ALTER TABLE auth.refresh_tokens
    ADD CONSTRAINT fk_refresh_user
    FOREIGN KEY (user_id)
    REFERENCES role.businesses(business_id);
"""

CREATE_reset_tokens_TABLE = """
    CREATE TABLE IF NOT EXISTS auth.password_reset_tokens (
        user_phone TEXT NOT NULL,
        token_hash CHAR(64) NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL,
        
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

        PRIMARY KEY (user_phone, token_hash)
    );
"""
CREATE_user_accounts_TABLE = """
    CREATE TABLE IF NOT EXISTS auth.user_accounts (
        main_user_id UUID NOT NULL,
        account_type TEXT NOT NULL CHECK (account_type IN ('user','business')),
        account_id UUID NOT NULL,

        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

        PRIMARY KEY (main_user_id, account_type, account_id)
    );
"""
async def setup_tables_auth(db_conn):
    """Создает таблицы в БД внутри схемы managers, если они еще не существуют.
    """
    await db_conn.execute_query(CREATE_refresh_tokens_TABLE)
    await db_conn.execute_query(CREATE_reset_tokens_TABLE)
    await db_conn.execute_query(CREATE_user_accounts_TABLE)

    logging.debug(f'Все таблицы в схеме "role" успешно созданы.')
