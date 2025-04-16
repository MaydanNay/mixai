import json
import logging
from typing import Any
from agents import Agent, RunContextWrapper, Tool

from src.modules.bot.AI_Consultant.memory_context import MemoryContext

class MyLifecycleHook():
    async def on_agent_start(context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext],) -> None:
        pass

    async def on_agent_end(context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], output: Any,) -> None:
        pass

    async def on_start(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext]):
        pass

    async def on_end(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], output: Any,):
        pass

    async def on_tool_start(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], tool: Tool) -> None:
        pass

    async def on_handoff(context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], source: Agent[MemoryContext],) -> None:
        pass

    async def on_tool_end(self, context: RunContextWrapper[MemoryContext], agent: Agent[MemoryContext], tool: Tool, result: str) -> None:
        logging.info(f"Tool: {tool}")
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