import json
import logging
from pathlib import Path
from typing import AsyncGenerator, Dict

from agents import Agent, Runner
from agents.tool import function_tool

from src.a2a.types import AgentCard
from src.a2a.agent.agent_client import call_agent
from src.modules.bots.hooks.basic_hook import Hook
from src.modules.bots.AI_Consultant.agents import OpenAIAgents

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AI_assistant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self, bot_id: str = None, access_token: str = None, customer_id: str = None) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id)

        # Загружаем конфигурацию агента-консультанта
        self.agent_card = "src/modules/bots/AI_Consultant/a2a/.well-known/agent.json"

        # # Инструмент для обращения к AI-консультанту с помощью декоратора function_tool
        # @function_tool(
        #     name_override="ask_consultant",
        #     description_override="Спросить у AI-консультанта о продуктах или заказах"
        # )
        # async def ask_consultant(query: str) -> AsyncGenerator[str, None]:
        #     full_query = "запрос от ассистента: " + query
        #     try:
        #         logger.info(f"Вызов call_agent с query: {full_query[:50]}...")
        #         async for chunk in call_agent(
        #             agent_url=self.agent_card,
        #             text=full_query,
        #             session_id="sess123",
        #             task_id="task123"
        #         ):
        #             yield chunk
        #         logger.info("Вызов call_agent завершен успешно")
        #     except Exception as e:
        #         logger.error(f"Ошибка в call_agent: {e}")
        #         yield "Произошла ошибка при обращении к консультанту. Попробуйте позже."

        @function_tool(
            name_override="ask_consultant",
            description_override="Спросить у AI-консультанта о продуктах или заказах"
        )
        async def ask_consultant(query: str) -> str:
            full_query = "запрос от ассистента: " + query
            response_chunks = []
            async for chunk in call_agent(
                agent_b_card=self.agent_card,
                message=full_query,
                session_id="sess123",
                task_id="task123"
            ):
                response_chunks.append(chunk)
            return "".join(response_chunks)


        # Получаем FunctionTool
        self.ask_consultant_tool = ask_consultant

        # Главный агент - AI-помощник
        self.AI_assistant = Agent(
            name="AI-помощник",
            instructions="""
                Ты должен помогать пользователю с различными задачами, в том числе с развитием его жизни, ты помощник-навигатор.
                Если пользователь хочет заказать цветы или узнать о продуктах,
                обратись к AI-консультанту с помощью инструмента 'ask_consultant_tool'.
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            hooks=Hook(),
            tools=[self.ask_consultant_tool]
        )

    async def invoke(self, user_message: str, session_id: str) -> str:
        logger.info(f"Начало invoke для session_id: {session_id}")
        try:
            # Загрузка и парсинг истории из памяти
            tool_result = await self.mcp_memory.call_tool(
                "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
            )
            if not tool_result.content or not isinstance(tool_result.content[0].text, str):
                logger.warning("История не найдена или имеет некорректный формат")
                history = []
            else:
                history = json.loads(tool_result.content[0].text)

            messages = []
            for record in history:
                customer_msg = json.loads(record.get("customer_message", "{}"))
                assistant_msg = json.loads(record.get("assistant_response", "{}"))
                messages.extend([customer_msg, assistant_msg])

            messages.append({"role": "user", "content": user_message})
            if len(messages) > 30:
                messages = messages[-30:]

            result = await Runner.run(self.AI_assistant, input=messages, context=self.mcp_memory)

            # Сохраняем историю
            await self.mcp_memory.call_tool(
                "save_memory", {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": user_message,
                    "assistant_message": result.final_output
                }
            )
            logger.info(f"invoke завершен успешно для session_id: {session_id}")
            return result.final_output
        except Exception as e:
            logger.error(f"Ошибка в invoke: {e}")
            return "Произошла ошибка. Попробуйте позже."

    async def stream(self, query: str, session_id: str) -> AsyncGenerator[Dict, None]:
        logger.info(f"Начало stream для session_id: {session_id}")
        try:
            # Загрузка истории
            tool_result = await self.mcp_memory.call_tool(
                "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
            )
            if not tool_result.content or not isinstance(tool_result.content[0].text, str):
                history = []
            else:
                history = json.loads(tool_result.content[0].text)

            messages = []
            for record in history:
                customer_msg = json.loads(record.get("customer_message", "{}"))
                assistant_msg = json.loads(record.get("assistant_response", "{}"))
                messages.extend([customer_msg, assistant_msg])

            messages.append({"role": "user", "content": query})
            if len(messages) > 30:
                messages = messages[-30:]

            full_text = ""
            result = Runner.run_streamed(self.AI_assistant, input=messages, context=self.mcp_memory)
            async for event in result.stream_events():
                if event.type == "run_item_stream_event":
                    if event.item.type == "tool_output_item" and event.item.tool_name == "ask_consultant":
                        chunk = event.item.output
                        full_text += chunk
                        yield {"is_task_complete": False, "updates": chunk, "content": None}
                    elif event.item.type == "text_item":
                        chunk = event.item.text
                        full_text += chunk
                        yield {"is_task_complete": False, "updates": chunk, "content": None}

            # Сохраняем историю окончательно
            await self.mcp_memory.call_tool(
                "save_memory", {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": query,
                    "assistant_message": full_text
                }
            )
            yield {"is_task_complete": True, "updates": None, "content": full_text}
            logger.info(f"stream завершен успешно для session_id: {session_id}")
        except Exception as e:
            logger.error(f"Ошибка в stream: {e}")
            yield {"is_task_complete": True, "updates": None, "content": "Произошла ошибка. Попробуйте позже."}