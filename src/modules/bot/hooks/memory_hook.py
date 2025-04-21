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

        # Извлекаем последнее сообщение пользователя
        user_msg = getattr(memory_server, "_current_user_message", None)
        if not user_msg:
            logging.error("User message for saving memory not found")
            return

        # Извлекаем последнее сообщение агента
        assistant_msg = getattr(output, "final_output", None) or str(output)

        logging.info(user_msg, assistant_msg)

        # Сохраняем пару "запрос-ответ" в память
        result: CallToolResult = await memory_server.call_tool(
            "save_memory",
            {
                "customer_id": memory_server.customer_id,
                "customer_message": user_msg,
                "assistant_message": assistant_msg,
            }
        )
        if result.isError:
            logging.error(f"Ошибка сохранения памяти: {result}")