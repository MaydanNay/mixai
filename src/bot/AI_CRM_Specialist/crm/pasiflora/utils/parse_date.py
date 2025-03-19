import logging
from dateutil import parser
from datetime import datetime

def parse_iso_date(date_str: str, data_name: str, file_name: str) -> datetime | None:
    """
    Утилитарная функция для парсинга ISO-формата даты с обработкой ошибок.
    """
    if not date_str:
        return None
    try:
        dt = parser.isoparse(date_str)
        return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt
    except Exception as e:
        logging.error(f"Ошибка при парсинге даты '{data_name} для {file_name}': {e}")
        return None