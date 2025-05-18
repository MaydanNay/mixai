import difflib
import logging
from typing import Dict, Any

from src.modules.connections.pasiflora.cache.get_cache import get_cache

async def get_bouquet_by_title(bouquet_title: str) -> Dict[str, Any]:
    """Проверяет букет в витрине или спецификациях по названию 
    и извлекает основные данные.
    """
    bouquet_cache = await get_cache.get_showcase()
    if not bouquet_cache:
        bouquet_cache = await get_cache.get_specifications()

    if not bouquet_cache:
        logging.error("Кэш пуст.")
        return {"error": "Кэш витрины и спецификаций пуст."}

    # Получаем список ключей (названия букетов)
    bouquet_keys = list(bouquet_cache.keys())

    # Используем difflib для поиска ближайшего совпадения
    best_matches = difflib.get_close_matches(bouquet_title, bouquet_keys, n=1, cutoff=0.3)
    if not best_matches:
        logging.error(f"Букет '{bouquet_title}' не найден.")
        return {"error": "Букет не найден."}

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