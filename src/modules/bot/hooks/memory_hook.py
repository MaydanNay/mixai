import json
import logging
from agents import AgentHooks, RunContextWrapper
from agents.mcp.server import CallToolResult


class MemoryHook(AgentHooks):
    """
    AgentHooks, который загружает историю до запуска агента и сохраняет новые сообщения после.
    """
    async def on_start(self, context: RunContextWrapper, agent, input):
        # Получаем MCP-сервер памяти
        memory_server = context.context

        # Извлекаем текущее сообщение пользователя
        user_msg = getattr(memory_server, "_current_user_message", None)
        if not user_msg:
            logging.error("User message for loading memory not found")
            return

        # Загружаем историю диалога
        result: CallToolResult = await memory_server.call_tool(
            "get_memory", {"customer_id": memory_server.customer_id}
        )
        if result.isError:
            logging.error(f"Ошибка загрузки памяти: {result}")
            return

        try:
            history = json.loads(result.content[0].text or "[]")
        except json.JSONDecodeError as e:
            logging.error(f"Ошибка декодирования истории: {e}")
            history = []

        memory_messages = []
        for entry in history:
            if cm := entry.get("customer_message"):
                memory_messages.append(cm)
            if ar := entry.get("assistant_response"):
                memory_messages.append(ar)

        # Добавляем текущее сообщение пользователя
        memory_messages.append({"role": "user", "content": user_msg})

        # Сохраняем сформированный список сообщений в контексте
        context.input = memory_messages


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

        logging.info(f"User: {user_msg} | Assistant: {assistant_msg}")

        # Сохраняем пару "запрос-ответ" в память
        result: CallToolResult = await memory_server.call_tool(
            "save_memory",
            {
                "customer_id": memory_server.customer_id,
                "user_message": user_msg,
                "assistant_message": assistant_msg,
            }
        )
        if result.isError:
            logging.error(f"Ошибка сохранения памяти: {result}")