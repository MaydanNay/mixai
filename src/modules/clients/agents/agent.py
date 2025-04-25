import json
import logging
from pathlib import Path
from typing import AsyncGenerator, Any, Dict
import uuid

from pydantic import BaseModel
from agents import Agent, Runner, FunctionTool, RunContextWrapper
from src.modules.bots.AI_Consultant.agents import OpenAIAgents
from src.a2a.agent.agent_client import call_agent

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AskArgs(BaseModel):
    query: str

# Функция-обработчик вызова AI-консультанта (возвращает поток)
async def invoke_ask_consultant(
    ctx: RunContextWrapper[Any],
    args_json: str
) -> AsyncGenerator[str, None]:
    """Обёртка для call_agent: принимает JSON с {"query": "..."},
    читает локальный agent.json и возвращает потоковый ответ.
    """
    args = AskArgs.model_validate_json(args_json)
    agent_card_path = ctx.runtime_state.get("agent_card")
    if not agent_card_path:
        raise RuntimeError("Путь к agent_card не передан в контекст инструмента")

    task_id = str(uuid.uuid4())

    # Стримим чанки из call_agent и отдаем дальше
    async for chunk in call_agent(
        agent_b_card=agent_card_path,
        message=args.query,
        session_id=ctx.runtime_state.get("session_id"),
        task_id=task_id,
    ):
        yield chunk

# Создаём FunctionTool для AI-консультанта
ask_consultant_tool = FunctionTool(
    name="ask_consultant",
    description="Спросить у AI-консультанта о продуктах или заказах",
    params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
    on_invoke_tool=invoke_ask_consultant,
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
        self.ask_consultant_tool = ask_consultant_tool

        # Главный агент - AI-помощник
        self.AI_assistant = Agent(
            name="AI-помощник",
            instructions="""
                Ты помощник навигатор. Если пользователь хочет заказать цветы или узнать о продуктах,
                сначала уточняй через инструмент 'ask_consultant', затем передавай результат пользователю.
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[self.ask_consultant_tool]
        )

    async def invoke(
        self,
        user_message: str,
        session_id: str
    ) -> str:
        """Синхронный вызов агента: полный ответ."""
        logger.info(f"Начало invoke для session_id: {session_id}")
        try:
            # Загрузка истории
            tool_result = await self.mcp_memory.call_tool(
                "get_memory",
                {"session_id": session_id, "customer_id": self.customer_id}
            )
            history = []
            if tool_result.content and isinstance(tool_result.content[0].text, str):
                history = json.loads(tool_result.content[0].text)

            # Формируем список сообщений
            messages = []
            for record in history:
                raw_user = record["customer_message"]
                customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
                raw_asst = record["assistant_response"]
                assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
                messages.extend([customer_msg, assistant_msg])

            input_messages = messages + [{"role": "user", "content": user_message}]
            # Ограничиваем длину истории
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]

            # Ждём полный ответ
            result = await Runner.run(
                self.AI_assistant,
                input=input_messages,
                context=self.mcp_memory
            )
            # Сохраняем историю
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
        """Стриминг-генератор: отдаём чанки текста по мере их появления."""
        logger.info(f"Начало stream для session_id: {session_id}")
        try:
            # Загрузка истории (аналогично invoke)
            tool_result = await self.mcp_memory.call_tool(
                "get_memory",
                {"session_id": session_id, "customer_id": self.customer_id}
            )
            history = []
            if tool_result.content and isinstance(tool_result.content[0].text, str):
                history = json.loads(tool_result.content[0].text)

            messages = []
            for record in history:
                raw_user = record["customer_message"]
                customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
                raw_asst = record["assistant_response"]
                assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
                messages.extend([customer_msg, assistant_msg])

            input_messages = messages + [{"role": "user", "content": query}]
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]

            # Контекст для инструмента
            runtime_state = {"agent_card": self.agent_card, "session_id": session_id}
            full_text = ""

            # Запускаем стриминг самого агента
            result = Runner.run_streamed(  # Используем потоковый метод :contentReference[oaicite:4]{index=4}
                self.AI_assistant,
                input=input_messages,
                context={"runtime_state": runtime_state}
            )

            # Итерация по событиям
            async for event in result.stream_events():  # async iterator :contentReference[oaicite:5]{index=5}
                # Основные события сгенерированного текста
                if event.type == "run_item_stream_event":
                    # Если это текст от основного агента
                    if event.item.type == "text_item":
                        chunk = event.item.text
                        full_text += chunk
                        yield {"is_task_complete": False, "updates": chunk, "content": None}
                    # Если это вывод инструмента ask_consultant
                    elif event.item.type == "tool_call_output_item" and event.item.tool_name == "ask_consultant":
                        # event.item.output — это AsyncGenerator из invoke_ask_consultant
                        async for consultant_chunk in event.item.output:
                            full_text += consultant_chunk
                            yield {"is_task_complete": False, "updates": consultant_chunk, "content": None}
                    else:
                        logger.debug(f"Необработанное событие: {event.item.type}")

            # Сохраняем историю по завершению
            await self.mcp_memory.call_tool(
                "save_memory",
                {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": query,
                    "assistant_message": full_text,
                }
            )
            # Финальный контент
            yield {"is_task_complete": True, "updates": None, "content": full_text}
            logger.info(f"stream завершен успешно для session_id: {session_id}")
        except Exception as e:
            logger.error(f"Ошибка в stream: {e}")
            yield {"is_task_complete": True, "updates": None, "content": "Произошла ошибка. Попробуйте позже."}
