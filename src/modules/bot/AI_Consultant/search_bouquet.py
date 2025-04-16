import difflib
import logging
from typing import Dict, Any

from src.modules.connections.crm.cache.db_cache import cache_pasiflora

import json
from src.modules.bot.AI_Consultant.memory_context import MemoryContext

async def process_bouquet_info(memory: MemoryContext, response_text: str) -> None:
    """
    Обрабатывает ответ от MCP-сервера и обновляет информацию о букете в MemoryContext.
    Предполагается, что response_text — это JSON-строка со следующими полями:
      bouquet_id, bouquet_name, bouquet_type.
    """
    try:
        data = json.loads(response_text)
        logging.info(data)
        bouquet_id = data.get("bouquet_id", "")
        bouquet_name = data.get("bouquet_name", "")
        bouquet_type = data.get("bouquet_type", "")

        # Обновляем контекст через метод update_bouquet_info
        memory.update_bouquet_info(bouquet_id, bouquet_name, bouquet_type)
        logging.info(f"MemoryContext обновлён: id={bouquet_id}, name={bouquet_name}, type={bouquet_type}")
    except Exception as e:
        logging.error(f"Ошибка обработки информации о букете: {e}")


async def get_bouquet_by_name(bouquet_name: str) -> Dict[str, Any]:
    """
    Выполняет нечеткий поиск букета в кэше витрины по названию букета,
    указанному пользователем. Если найдено соответствие, возвращает bouquet_id
    и точное название букета (ключ, по которому найдено соответствие).
    """
    showcase = await cache_pasiflora.get_showcase()

    if showcase:
        # Получаем список ключей (названий букетов)
        bouquet_keys = list(showcase.keys())

        # Используем difflib для поиска ближайшего совпадения
        best_matches = difflib.get_close_matches(bouquet_name, bouquet_keys, n=1, cutoff=0.3)
        if best_matches:
            best_match = best_matches[0]
            bouquet_info = showcase[best_match]

            bouquet_id = bouquet_info.get("bouquet_id")
            bouquet_type = bouquet_info.get("bouquet_type")

            # Если bouquet_id отсутствует, возвращаем ошибку
            if not bouquet_id:
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_id")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_id"}
            
            # Если bouquet_name отсутствует, возвращаем ошибку
            if not best_match:
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_name")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_name"}
            
            # Если bouquet_type отсутствует, возвращаем ошибку
            if not bouquet_type:
                logging.error(f"Найденный букет ({best_match}) не содержит bouquet_type")
                return {"error": f"Найденный букет ({best_match}) не содержит bouquet_type"}

            return {
                "bouquet_id": bouquet_id,
                "bouquet_name": best_match,
                "bouquet_type": bouquet_type
            }
        else:
            logging.error(f"Букет с именем '{bouquet_name}' не найден в витрине.")
            return {"error": "Букет не найден"}
    else:
        logging.error("Кэш витрины пуст.")
        return {"error": "Кэш витрины пуст."}