import difflib
import logging
from typing import Dict, Any

from agents import Agent, RunContextWrapper, Tool

from src.modules.connections.crm.cache.db_cache import cache_pasiflora

import json
from src.modules.bot.AI_Consultant.memory_context import MemoryContext

class MyLifecycleHook():
    async def on_start(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext]):
        pass

    async def on_end(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], output: Any,):
        pass

    async def on_tool_start(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], tool: Tool, result: str) -> None:
        pass

    async def on_tool_end(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], tool: Tool, result: str) -> None:
        if tool.name in ["get_showcase", "get_specifications"]:
            try:
                # 1. Получаем реальный MemoryContext
                memory_ctx: MemoryContext = context.context

                data = json.loads(result)
                bouquet_id = data.get("bouquet_id")
                bouquet_name = data.get("bouquet_name")
                bouquet_type = data.get("bouquet_type")
                if bouquet_id and bouquet_name and bouquet_type:
                    memory_ctx.update_bouquet_info(bouquet_id, bouquet_name, bouquet_type)
                    logging.info(
                        f"Обновлена информация о букете через хук: ID={bouquet_id}, Name={bouquet_name}, Type={bouquet_type}"
                    )
                else:
                    logging.warning("Не все ключи для букета найдены в результате инструмента")
            except json.JSONDecodeError as e:
                logging.error(f"Ошибка парсинга JSON в хуке on_tool_end: {e}")
            except Exception as ex:
                logging.error(f"Ошибка при обновлении информации о букете в хуке: {ex}")



# async def get_bouquet_by_name(bouquet_name: str) -> Dict[str, Any]:
#     """
#     Выполняет нечеткий поиск букета в кэше витрины по названию букета,
#     указанному пользователем. Если найдено соответствие, возвращает bouquet_id
#     и точное название букета (ключ, по которому найдено соответствие).
#     """
#     showcase = await cache_pasiflora.get_showcase()

#     if showcase:
#         # Получаем список ключей (названий букетов)
#         bouquet_keys = list(showcase.keys())

#         # Используем difflib для поиска ближайшего совпадения
#         best_matches = difflib.get_close_matches(bouquet_name, bouquet_keys, n=1, cutoff=0.3)
#         if best_matches:
#             best_match = best_matches[0]
#             bouquet_info = showcase[best_match]

#             bouquet_id = bouquet_info.get("bouquet_id")
#             bouquet_type = bouquet_info.get("bouquet_type")

#             # Если bouquet_id отсутствует, возвращаем ошибку
#             if not bouquet_id:
#                 logging.error(f"Найденный букет ({best_match}) не содержит bouquet_id")
#                 return {"error": f"Найденный букет ({best_match}) не содержит bouquet_id"}
            
#             # Если bouquet_name отсутствует, возвращаем ошибку
#             if not best_match:
#                 logging.error(f"Найденный букет ({best_match}) не содержит bouquet_name")
#                 return {"error": f"Найденный букет ({best_match}) не содержит bouquet_name"}
            
#             # Если bouquet_type отсутствует, возвращаем ошибку
#             if not bouquet_type:
#                 logging.error(f"Найденный букет ({best_match}) не содержит bouquet_type")
#                 return {"error": f"Найденный букет ({best_match}) не содержит bouquet_type"}

#             return {
#                 "bouquet_id": bouquet_id,
#                 "bouquet_name": best_match,
#                 "bouquet_type": bouquet_type
#             }
#         else:
#             logging.error(f"Букет с именем '{bouquet_name}' не найден в витрине.")
#             return {"error": "Букет не найден"}
#     else:
#         logging.error("Кэш витрины пуст.")
#         return {"error": "Кэш витрины пуст."}