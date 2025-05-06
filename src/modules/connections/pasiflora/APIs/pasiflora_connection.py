import logging

from src.database.db_connection import db_conn

# Коннектор для подключения к API Pasiflora.
async def pasiflora_connection(agent_id):
    try:
        pool = await db_conn.init_db_pool()
        async with pool.acquire() as connection:
            row = await connection.fetchrow("""
                SELECT crm_username, crm_access_token, crm_refresh_token FROM services.bot_crm WHERE agent_id = $1
            """, agent_id
            )

        if row is None:
            logging.error("Данные подключения не найдены для agent_id: %s", agent_id)
            return None, None, None, None
        
        crm_username = row["crm_username"] if row else None
        crm_access_token = row["crm_access_token"] if row else None
        crm_refresh_token = row["crm_refresh_token"] if row else None

        base_url = f"https://{crm_username}.posiflora.com/api/v1"
        headers = {
            "Authorization": f"Bearer {crm_access_token}",
            "Content-Type": "application/vnd.api+json"
        }
        return crm_access_token, crm_refresh_token, base_url, headers
    except Exception as e:
        logging.getLogger(__name__).error(f"Ошибка получения данных подключения из БД: {e}")
        return None, None, None, None