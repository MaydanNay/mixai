import json
import logging
from typing import Any
from agents import Agent, Tool
from agents.lifecycle import AgentHooks
from agents import RunContextWrapper

from src.modules.bot.AI_Consultant.memory_context import MemoryContext

class MyLifecycleHook(AgentHooks[MemoryContext]):
    async def on_start(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
    ) -> None:
        # Например, можно инициализировать какие-то данные перед началом работы агента
        logging.debug(f"Agent {agent.name} starting with context {context.context}")

    async def on_end(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        output: Any,
    ) -> None:
        # Логируем финальный результат
        logging.debug(f"Agent {agent.name} finished with output: {output}")

    async def on_handoff(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        source: Agent[MemoryContext],
    ) -> None:
        # Когда агент передаёт управление этому агенту
        logging.debug(f"Handoff to {agent.name} from {source.name}")

    async def on_tool_start(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        tool: Tool,
    ) -> None:
        logging.info(f"Tool {tool.name} is about to run")

    async def on_tool_end(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        tool: Tool,
        result: str,
    ) -> None:
        logging.info(f"Tool {tool.name} finished with result: {json.dumps(result, indent=4, ensure_ascii=False)}")

        if tool.name in ["get_showcase", "get_specifications"]:
            try:
                # Достаём реальный MemoryContext из обёртки
                memory_ctx: MemoryContext = context.context  

                data = json.loads(result)
                logging.info(f"data hook: {data}")
                bouquet_id   = data.get("bouquet_id")
                bouquet_title = data.get("bouquet_title")
                bouquet_type = data.get("bouquet_type")

                if bouquet_id and bouquet_title and bouquet_type:
                    memory_ctx.update_bouquet_info(bouquet_id, bouquet_title, bouquet_type)
                    logging.info(
                        f"Обновлена информация о букете через хук: "
                        f"bouquet_id={bouquet_id}, bouquet_title={bouquet_title}, bouquet_type={bouquet_type}"
                    )
                else:
                    logging.warning("Не все ключи для букета найдены в результате инструмента")
            except json.JSONDecodeError as e:
                logging.error(f"Ошибка парсинга JSON в хуке on_tool_end: {e}")
            except Exception as ex:
                logging.error(f"Ошибка при обновлении информации о букете в хуке: {ex}")
