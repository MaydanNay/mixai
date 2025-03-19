import logging
from database.db_connection import db_conn

# Внутренний кэш для хранения данных ботов.
_bots_cache = {}

async def get_all_bots(refresh: bool = False):
    """
    Возвращает словарь всех ботов с их данными (bot_id, bot_name, crm).
    Если refresh=True, данные будут извлечены заново из базы данных,
    иначе используется кэш, если он уже заполнен.
    """
    global _bots_cache
    if refresh or not _bots_cache:
        query = "SELECT bot_id, bot_name, crm, crm_username, crm_password FROM bots.bots"
        try:
            records = await db_conn.execute_query(query, fetch=True)
            _bots_cache = {
                record['bot_id']: {
                    'bot_name': record['bot_name'],
                    'crm': record['crm'],
                    'crm_username': record['crm_username'],
                    'crm_password': record['crm_password']
                } for record in records
            }
            logging.info("Данные ботов успешно извлечены и сохранены в кэше.")
        except Exception as e:
            logging.error(f"Ошибка при извлечении данных из bots.bots: {e}")
            _bots_cache = {}
    return _bots_cache

async def refresh_bots_cache():
    """
    Принудительно обновляет кэш данных ботов и возвращает его.
    """
    return await get_all_bots(refresh=True)