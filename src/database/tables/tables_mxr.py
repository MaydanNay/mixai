CREATE_notifications_TABLE = """
    CREATE TABLE IF NOT EXISTS mxr.notifications (
        id BIGSERIAL PRIMARY KEY,
        mxr TEXT NOT NULL,
        type TEXT NOT NULL,                      -- 'order', позже можно добавить другие типы
        payload JSONB,                           -- данные о заказе (товары и т.п.)
        customer_name TEXT,
        customer_phone TEXT,
        customer_comment TEXT,
        created_at TIMESTAMPTZ DEFAULT now(),
        is_read BOOLEAN DEFAULT FALSE
    );
"""



CREATE_calendar_TABLE = """
    CREATE TABLE IF NOT EXISTS mxr.calendar (
        id SERIAL PRIMARY KEY,
        role VARCHAR(20) NOT NULL DEFAULT 'user',
        user_id UUID NOT NULL,

        task_id UUID NOT NULL UNIQUE,
        title TEXT NOT NULL,
        description TEXT,
        start_date DATE NOT NULL,
        end_date DATE,
        start_time TIME NOT NULL,
        end_time TIME,
        status TEXT NOT NULL DEFAULT 'none',

        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
"""

CREATE_mixlink_TABLE = """
    CREATE TABLE IF NOT EXISTS mxr.mixlink (
        id SERIAL PRIMARY KEY,
        role VARCHAR(20) NOT NULL DEFAULT 'user',
        mxr VARCHAR(60) NOT NULL UNIQUE,
        owner_id UUID NOT NULL UNIQUE,
        
        mixlink_name VARCHAR(255),
        mixlink_niche TEXT,
        mixlink_description TEXT,
        
        links JSONB DEFAULT '[]'::jsonb,
        blocks JSONB DEFAULT '[]'::jsonb,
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
        BEFORE UPDATE ON role.businesses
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
    await db_conn.execute_query(CREATE_calendar_TABLE)
