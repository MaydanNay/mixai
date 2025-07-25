import logging

CREATE_users_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.users (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20) NOT NULL,
    mxr VARCHAR(60) NOT NULL,
    is_manager BOOL DEFAULT FALSE,
    is_business BOOL DEFAULT FALSE,

    user_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    user_name VARCHAR(255) NOT NULL,
    user_phone VARCHAR(20) NOT NULL UNIQUE,
    user_email VARCHAR(255),
    user_city VARCHAR(100),
    user_password TEXT NOT NULL,
    user_profile_avatar_image TEXT,
    user_profile_cover_image TEXT,
    user_profile_cover_position TEXT DEFAULT '0px 0px',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""



CREATE_managers_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.managers (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20) NOT NULL,
    mxr VARCHAR(60) NOT NULL,

    manager_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    manager_name VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    manager_phone VARCHAR(20) NOT NULL UNIQUE,
    manager_email VARCHAR(255),
    manager_city VARCHAR(100),
    manager_password TEXT NOT NULL,
    manager_profile_cover_image TEXT,
    manager_profile_avatar_image TEXT,
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

ALTER_managers_TABLE = """
    ALTER TABLE managers_and_businesses.managers
    ALTER COLUMN role SET DEFAULT 'manager';
"""

CREATE_managers_TRIGGER = """
    DO $$
    BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgname = 'trg_update_timestamp'
    ) THEN
        CREATE TRIGGER trg_update_timestamp
        BEFORE UPDATE ON managers_and_businesses.managers
        FOR EACH ROW
        EXECUTE PROCEDURE update_updated_at_column();
    END IF;
    END;
    $$;
"""



CREATE_businesses_TABLE = """
CREATE TABLE IF NOT EXISTS managers_and_businesses.businesses (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20) NOT NULL,
    mxr VARCHAR(60) NOT NULL,
    manager TEXT,
    agent_id TEXT,

    business_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    business_name VARCHAR(255) NOT NULL,
    business_owner_name VARCHAR(255),
    business_phone VARCHAR(20) NOT NULL UNIQUE,
    business_email VARCHAR(255),
    business_city VARCHAR(100),
    business_password TEXT NOT NULL,
    
    business_niche TEXT,
    business_description TEXT,
    business_address TEXT,
    business_days TEXT,
    business_hours TEXT,
    business_delivery TEXT,
    business_payment TEXT,
    business_payment_type TEXT,
    
    business_links JSONB NOT NULL DEFAULT '[]'::jsonb,
    business_blocks JSONB DEFAULT '[]'::jsonb,
    business_text_blocks JSONB DEFAULT '[]'::jsonb,
    business_youtube_blocks JSONB DEFAULT '[]'::jsonb,
    business_products JSONB DEFAULT '[]'::jsonb,

    business_phone_2 VARCHAR(20),
    business_website TEXT,
    business_instagram TEXT,
    business_whatsapp TEXT,
    business_telegram TEXT,

    business_profile_avatar_image TEXT,
    business_profile_cover_image TEXT,
    business_profile_cover_position TEXT DEFAULT '0px 0px',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

CREATE_update_at_FUNCTION = """
    DO $do$
    BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_proc
        WHERE proname = 'update_updated_at_column'
    ) THEN
        CREATE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $fn$
        BEGIN
        NEW.updated_at = NOW();
        RETURN NEW;
        END;
        $fn$ LANGUAGE plpgsql;
    END IF;
    END;
    $do$;
"""

CREATE_businesses_TRIGGER = """
    DO $$
    BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgname = 'trg_update_timestamp'
    ) THEN
        CREATE TRIGGER trg_update_timestamp
        BEFORE UPDATE ON managers_and_businesses.businesses
        FOR EACH ROW
        EXECUTE PROCEDURE update_updated_at_column();
    END IF;
    END;
    $$;
"""

ALTER_businesses_TABLE = """
    ALTER TABLE managers_and_businesses.businesses
    ALTER COLUMN role SET DEFAULT 'business';
"""

async def setup_tables_managers_and_businesses(db_conn):
    """Создает таблицы в БД, если они еще не существуют"""
    await db_conn.execute_query(CREATE_update_at_FUNCTION)

    await db_conn.execute_query(CREATE_users_TABLE)

    await db_conn.execute_query(CREATE_managers_TABLE)
    await db_conn.execute_query(CREATE_managers_TRIGGER)
    await db_conn.execute_query(ALTER_managers_TABLE)

    await db_conn.execute_query(CREATE_businesses_TABLE)
    await db_conn.execute_query(CREATE_businesses_TRIGGER)
    await db_conn.execute_query(ALTER_businesses_TABLE)

    logging.debug(f'Все таблицы в схеме "managers_and_businesses" успешно созданы.')
