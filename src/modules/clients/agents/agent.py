import json
import logging
from pathlib import Path
from typing import AsyncGenerator, Any, Dict, List
import uuid
import asyncio

from pydantic import BaseModel
from agents import Agent, Runner, FunctionTool, RunContextWrapper
from src.modules.bots.AI_Consultant.agents import OpenAIAgents
from src.a2a.agent.agent_client import call_agent

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AskArgs(BaseModel):
    query: str

# Асинхронный генератор для стриминга из AI-консультанта
async def invoke_ask_consultant(
    ctx: RunContextWrapper[Any],
    args_json: str
) -> AsyncGenerator[str, None]:
    """Стримим чанки из call_agent."""
    args = AskArgs.model_validate_json(args_json)
    agent_card_path = ctx.runtime_state.get("agent_card")
    if not agent_card_path:
        raise RuntimeError("Путь к agent_card не передан в контекст инструмента")

    task_id = str(uuid.uuid4())

    async for chunk in call_agent(
        agent_b_card=agent_card_path,
        message=args.query,
        session_id=ctx.runtime_state.get("session_id"),
        task_id=task_id,
    ):
        yield chunk

# Синхронная обёртка: собирает все чанки и возвращает строку
async def invoke_ask_consultant_sync(
    ctx: RunContextWrapper[Any],
    args_json: str
) -> str:
    """Вызывает invoke_ask_consultant и возвращает полный ответ строкой."""
    chunks: List[str] = []
    async for chunk in invoke_ask_consultant(ctx, args_json):
        chunks.append(chunk)
        # yield control для переключения контекста (опционально)
        await asyncio.sleep(0)
    return "".join(chunks)

# FunctionTool для стриминга
ask_consultant_tool_stream = FunctionTool(
    name="ask_consultant",  # идентификатор инструмента
    description="Спросить у AI-консультанта о продуктах или заказах (stream)",
    params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
    on_invoke_tool=invoke_ask_consultant,
)

# FunctionTool для invoke
ask_consultant_tool_sync = FunctionTool(
    name="ask_consultant",  # тот же идентификатор, но sync режим
    description="Спросить у AI-консультанта о продуктах или заказах (sync)",
    params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
    on_invoke_tool=invoke_ask_consultant_sync,
)

class AI_assistant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(
        self,
        bot_id: str = None,
        access_token: str = None,
        customer_id: str = None
    ) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id)

        # Путь к карте агента-консультанта
        self.agent_card = "src/modules/bots/AI_Consultant/a2a/.well-known/agent.json"

        # Agent для invoke (sync)
        self.AI_assistant_sync = Agent(
            name="AI-помощник-sync",
            instructions="""
                Ты помощник навигатор. Если пользователь хочет заказать цветы или узнать о продуктах,
                сначала уточняй через инструмент 'ask_consultant', затем передавай результат пользователю.
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[ask_consultant_tool_sync],
        )

        # Agent для stream (async)
        self.AI_assistant_stream = Agent(
            name="AI-помощник-stream",
            instructions="""
                Ты помощник навигатор. Если пользователь хочет заказать цветы или узнать о продуктах,
                сначала уточняй через инструмент 'ask_consultant', затем передавай результат пользователю.
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[ask_consultant_tool_stream],
        )

    async def invoke(
        self,
        user_message: str,
        session_id: str
    ) -> str:
        """Синхронный вызов агента: возвращает полный ответ."""
        logger.info(f"Начало invoke для session_id: {session_id}")
        try:
            # Получаем историю из памяти
            tool_result = await self.mcp_memory.call_tool(
                "get_memory",
                {"session_id": session_id, "customer_id": self.customer_id}
            )
            history = []
            if tool_result.content and isinstance(tool_result.content[0].text, str):
                history = json.loads(tool_result.content[0].text)

            # Формируем сообщения
            messages = []
            for record in history:
                raw_user = record["customer_message"]
                user_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
                raw_asst = record["assistant_response"]
                asst_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
                messages.extend([user_msg, asst_msg])

            input_messages = messages + [{"role": "user", "content": user_message}]
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]

            # Ждём полный ответ через run
            result = await Runner.run(
                self.AI_assistant_sync,
                input=input_messages,
                context=self.mcp_memory
            )

            # Сохраняем в память
            await self.mcp_memory.call_tool(
                "save_memory",
                {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": user_message,
                    "assistant_message": result.final_output,
                }
            )
            logger.info(f"invoke завершен успешно для session_id: {session_id}")
            return result.final_output
        except Exception as e:
            logger.error(f"Ошибка в invoke: {e}")
            return "Произошла ошибка. Попробуйте позже."

    async def stream(
        self,
        query: str,
        session_id: str
    ) -> AsyncGenerator[Dict, None]:
        """Стриминг-генератор: отдаём чанки текста по мере генерации."""
        logger.info(f"Начало stream для session_id: {session_id}")
        try:
            # Получаем историю из памяти
            tool_result = await self.mcp_memory.call_tool(
                "get_memory",
                {"session_id": session_id, "customer_id": self.customer_id}
            )
            history = []
            if tool_result.content and isinstance(tool_result.content[0].text, str):
                history = json.loads(tool_result.content[0].text)

            # Формируем сообщения
            messages = []
            for record in history:
                raw_user = record["customer_message"]
                user_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
                raw_asst = record["assistant_response"]
                asst_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
                messages.extend([user_msg, asst_msg])

            input_messages = messages + [{"role": "user", "content": query}]
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]

            # Контекст для инструмента
            runtime_state = {"agent_card": self.agent_card, "session_id": session_id}
            full_text = ""

            # Запускаем стриминг агента
            result = Runner.run_streamed(
                self.AI_assistant_stream,
                input=input_messages,
                context={"runtime_state": runtime_state}
            )
            # Итерируем события
            async for event in result.stream_events():
                if event.type == "run_item_stream_event":
                    # Текст от агента
                    if event.item.type == "text_item":
                        chunk = event.item.text
                        full_text += chunk
                        yield {"is_task_complete": False, "updates": chunk, "content": None}
                    # Вывод инструмента
                    elif event.item.type == "tool_call_output_item" \
                         and event.item.tool_name == "ask_consultant":
                        async for consultant_chunk in event.item.output:
                            full_text += consultant_chunk
                            yield {"is_task_complete": False, "updates": consultant_chunk, "content": None}
                    else:
                        logger.debug(f"Необработанное событие: {event.item.type}")

            # Сохраняем историю
            await self.mcp_memory.call_tool(
                "save_memory",
                {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": query,
                    "assistant_message": full_text,
                }
            )
            # Финальный результат
            yield {"is_task_complete": True, "updates": None, "content": full_text}
            logger.info(f"stream завершен успешно для session_id: {session_id}")
        except Exception as e:
            logger.error(f"Ошибка в stream: {e}")
            yield {"is_task_complete": True, "updates": None, "content": "Произошла ошибка. Попробуйте позже."}
