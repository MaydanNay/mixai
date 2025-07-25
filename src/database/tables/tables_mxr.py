import logging

DROP_COLUMN = """
    ALTER TABLE mxr.mixlink
    DROP COLUMN user_id;
"""

ADD_COLUMB = """   
    ALTER TABLE mxr.mixlink
    ADD COLUMN user_id UUID NOT NULL;
"""

ADD_CONSTRAINT = """
    ALTER TABLE mxr.mixlink
    ADD CONSTRAINT fk_mixlink_user
        FOREIGN KEY (user_id)
        REFERENCES managers_and_businesses.users(user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE;
"""
CREATE_mixlink_TABLE = """
CREATE TABLE IF NOT EXISTS mxr.mixlink (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20) NOT NULL DEFAULT 'user',

    mxr VARCHAR(60) NOT NULL,
    user_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    mixlink_name VARCHAR(255) NOT NULL,
    mixlink_niche TEXT,
    mixlink_description TEXT,
    
    links JSONB NOT NULL DEFAULT '[]'::jsonb,
    image_blocks JSONB DEFAULT '[]'::jsonb,
    text_blocks JSONB DEFAULT '[]'::jsonb,
    youtube_blocks JSONB DEFAULT '[]'::jsonb,
    products JSONB DEFAULT '[]'::jsonb,

    profile_avatar_image TEXT,
    profile_cover_image TEXT,
    profile_cover_position TEXT DEFAULT '0px 0px',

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

CREATE_mixlink_TRIGGER = """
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

async def setup_tables_mixlink(db_conn):
    """Создает таблицы в БД, если они еще не существуют"""
    await db_conn.execute_query(CREATE_update_at_FUNCTION)
    await db_conn.execute_query(CREATE_mixlink_TABLE)
    await db_conn.execute_query(CREATE_mixlink_TRIGGER)

    await db_conn.execute_query(DROP_COLUMN)
    await db_conn.execute_query(ADD_COLUMB)
    await db_conn.execute_query(ADD_CONSTRAINT)

    logging.debug(f'Все таблицы в схеме "managers_and_businesses" успешно созданы.')
