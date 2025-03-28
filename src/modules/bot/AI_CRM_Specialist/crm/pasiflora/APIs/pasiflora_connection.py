import logging

from src.database.db_connection import db_conn

async def pasiflora_connection(bot_id):
    """
    Извлекает данные подключения к API Pasiflora один раз.
    """
    try:
        pool = await db_conn.init_db_pool()
        async with pool.acquire() as connection:
            row = await connection.fetchrow(
                'SELECT crm_username, accesstoken, refreshtoken FROM bots.bots WHERE bot_id = $1', bot_id)
        crm_username = row["crm_username"] if row else None
        access_token = row["accesstoken"] if row else None
        refresh_token = row["refreshtoken"] if row else None

        base_url = f"https://{crm_username}.posiflora.com/api/v1"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/vnd.api+json"
        }
        return access_token, refresh_token, base_url, headers
    except Exception as e:
        logging.getLogger(__name__).error(f"Ошибка получения данных подключения из БД: {e}")
        return None, None, None, None