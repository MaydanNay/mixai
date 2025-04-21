import json
import logging
from agents import AgentHooks, RunContextWrapper
from agents.mcp.server import CallToolResult


class MemoryHook(AgentHooks):
    """
    AgentHooks, который загружает историю до запуска агента и сохраняет новые сообщения после.
    """

    async def on_end(self, context: RunContextWrapper, agent, output) -> None:
        # Получаем MCP-сервер памяти
        memory_server = context.context

        # Извлекаем последний пользовательский запрос
        last_user = context.input[-1]["content"]

        # Формируем ответ ассистента
        assistant_msg = getattr(output, "value", None) or str(output)

        logging.info(last_user, assistant_msg)

        customer_message = {"role": "user", "content": last_user}
        assistant_records = {"role": "assistant", "content": assistant_msg}

        # Сохраняем пару "запрос-ответ" в память
        result: CallToolResult = await memory_server.call_tool(
            "save_memory",
            {
                "customer_id": memory_server.customer_id,
                "customer_message": customer_message,
                "assistant_message": assistant_records,
            }
        )
        if result.isError:
            logging.error(f"Ошибка сохранения памяти: {result}")