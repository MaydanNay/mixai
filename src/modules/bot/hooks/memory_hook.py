import json
import logging
from agents import AgentHooks, RunContextWrapper
from agents.mcp.server import CallToolResult


class MemoryHook(AgentHooks):
    """
    AgentHooks, который загружает историю до запуска агента и сохраняет новые сообщения после.
    """
    async def on_start(self, context: RunContextWrapper, agent, **kwargs) -> None:
        # Получаем MCP-сервер памяти
        memory_server = context.context

        # Запрашиваем историю диалога (JSON-строка)
        result: CallToolResult = await memory_server.call_tool(
            "get_memory",
            {"customer_id": memory_server.customer_id}
        )
        if result.isError:
            logging.error(f"Failed to load memory: {result}")
            return

        # Десериализуем историю в список сообщений
        raw = result.content[0].text
        history = json.loads(raw)

        # Преобразуем в формат LLM-сообщений
        memory_messages = [
            {"role": msg["role"], "content": msg["content"]}
            for msg in history
        ]

        logging.info(memory_messages)

        # Объединяем историю с текущим input
        all_messages = memory_messages + context.input

        # Ограничиваем историю диалога
        MAX_MESSAGES = 30
        if len(all_messages) > MAX_MESSAGES:
            all_messages = all_messages[-MAX_MESSAGES:]

        # Присваиваем ограниченный список обратно в context.input
        context.input = all_messages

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