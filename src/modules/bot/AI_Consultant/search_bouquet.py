import difflib
import logging
from typing import Dict, Any

from src.modules.connections.crm.cache.db_cache import cache_pasiflora

async def get_bouquet_by_title(bouquet_title: str) -> Dict[str, Any]:
    """
    Выполняет нечеткий поиск букета в кэше витрины по названию букета,
    указанному пользователем. Если найдено соответствие, возвращает bouquet_id
    и точное название букета (ключ, по которому найдено соответствие).
    """
    
    bouquet_cache = await cache_pasiflora.get_showcase()

    if bouquet_cache:
        # Получаем список ключей (названий букетов)
        bouquet_keys = list(bouquet_cache.keys())

        # Используем difflib для поиска ближайшего совпадения
        best_matches = difflib.get_close_matches(bouquet_title, bouquet_keys, n=1, cutoff=0.3)
        if best_matches:
            best_match = best_matches[0]
            bouquet_info = bouquet_cache[best_match]

            bouquet_id = bouquet_info.get("bouquet_id")
            bouquet_type = bouquet_info.get("bouquet_type")

            # Если bouquet_id отсутствует, возвращаем ошибку
            if not bouquet_id:
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_id")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_id"}
            
            # Если bouquet_title отсутствует, возвращаем ошибку
            if not best_match:
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_title")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_title"}
            
            # Если bouquet_type отсутствует, возвращаем ошибку
            if not bouquet_type:
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_type")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_type"}

            return {
                "bouquet_id": bouquet_id,
                "bouquet_title": best_match,
                "bouquet_type": bouquet_type
            }
        else:
            logging.error(f"Букет с именем '{bouquet_title}' не найден в витрине.")
            return {"error": "Букет не найден"}
    else:
        logging.error("Кэш витрины пуст.")
        return {"error": "Кэш витрины пуст."}