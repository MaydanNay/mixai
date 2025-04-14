import difflib
import logging
from typing import Dict, Any

from src.modules.connections.crm.cache.db_cache import convert_all_to_string, cache_pasiflora

async def get_bouquet_by_name(bouquet_name: str) -> Dict[str, Any]:
    """
    Выполняет нечеткий поиск букета в кэше витрины по названию букета,
    указанному пользователем. Если найдено соответствие, возвращает bouquet_id
    и точное название букета (ключ, по которому найдено соответствие).
    """
    showcase = cache_pasiflora.get_showcase()

    if showcase:
        # Получаем список ключей (названий букетов)
        bouquet_keys = list(showcase.keys())

        # Используем difflib для поиска ближайшего совпадения
        best_matches = difflib.get_close_matches(bouquet_name, bouquet_keys, n=1, cutoff=0.5)
        if best_matches:
            best_match = best_matches[0]
            bouquet_info = showcase[best_match]

            # Если bouquet_id отсутствует, возвращаем ошибку
            if not bouquet_info.get("bouquet_id"):
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_id")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_id"}
            return {
                "bouquet_id": bouquet_info["bouquet_id"],
                "bouquet_name": best_match
            }
        else:
            logging.error("Букет с именем '%s' не найден в витрине.", bouquet_name)
            return {"error": "Букет не найден"}
    else:
        logging.error("Кэш витрины пуст.")
        return {"error": "Кэш витрины пуст."}