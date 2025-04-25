import json
import logging
import os
from pathlib import Path
from agents.tool import Tool

from typing import AsyncGenerator, Dict
from agents import Agent, Runner, ItemHelpers

from src.a2a.types import AgentCard
from src.a2a.agent.agent_client import call_agent
from src.a2a.client import A2AClient, A2ACardResolver

from src.modules.bots.hooks.basic_hook import Hook
from src.modules.bots.AI_Consultant.agents import OpenAIAgents

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AskConsultantTool():
    def __init__(self, agent_b_card):
        input_schema = {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Запрос к AI-консультанту"}
            },
            "required": ["query"]
        }

        super().__init__(
            name="ask_consultant",
            description="Спросить у AI-консультанта о продуктах или заказах",
            inputSchema=input_schema
        )
        self.agent_b_card = agent_b_card

    async def run(self, query: str, session_id: str = "sess123", task_id: str = "task123") -> AsyncGenerator[str, None]:
        query = "запрос от ассистента: " + query
        try:
            logger.info(f"Вызов call_agent с query: {query[:50]}...")
            async for chunk in call_agent(
                agent_b_card=self.agent_b_card,
                message=query,
                session_id=session_id,
                task_id=task_id
            ):
                yield chunk
            logger.info("Вызов call_agent завершен успешно")
        except Exception as e:
            logger.error(f"Ошибка в call_agent: {e}")
            yield "Произошла ошибка при обращении к консультанту. Попробуйте позже."

class AI_assistant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self, bot_id: str = None, access_token: str = None, customer_id: str = None, tools: list = None) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id, tools=tools)
        
        # Конфигурируемый полный путь
        # raw_json = Path("src/modules/bots/AI_Consultant/a2a/.well-known/agent.json").read_text(encoding="utf-8")
        self.agent_card = "src/modules/bots/AI_Consultant/a2a/.well-known/agent.json"

        # Конфигурируемый URL через переменные окружения
        # agent_b_url = "https://127.0.0.1:8001/a2a/foryouflowers"
        # self.resolver = A2ACardResolver(agent_card)
        # self.agent_b_card = self.resolver.get_agent_card()

        # Инструмент без дублирования параметров
        self.ask_consultant_tool = AskConsultantTool(agent_b_card=self.agent_card)

        # Главный агент - AI-помощник
        self.AI_assistant = Agent(
            name="AI-помощник",
            instructions="""
                Ты должен помогать пользователю с различными задачами в том числе с развитием его жизни, ты помощник навигатор
                Если пользователь хочет заказать цветы или узнать о продуктах,
                обратись к AI-консультанту с помощью инструмента 'ask_consultant_tool'.
                Например, если пользователь говорит "мне нужно цветы заказать",
                спроси его "мне поискать букет?", а после подтверждения
                отправь запрос консультанту: "какие у вас букеты есть?"
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            hooks=Hook(),
            tools=[self.ask_consultant_tool]
        )

    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-помощника.
        """
        logger.info(f"Начало invoke для session_id: {session_id}")
        
        try:
            # Загружаем историю из MCP-памяти
            tool_result = await self.mcp_memory.call_tool(
                "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
            )
            
            # Проверка на наличие и корректность истории
            if not tool_result.content or not isinstance(tool_result.content[0].text, str):
                logger.warning("История не найдена или имеет некорректный формат")
                history = []
            else:
                history = json.loads(tool_result.content[0].text)
            
            messages = []
            for record in history:
                raw_user = record["customer_message"]
                customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
                raw_asst = record["assistant_response"]
                assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
                messages.extend([customer_msg, assistant_msg])
            
            # Добавляем новое сообщение пользователя
            input_messages = messages + [{"role": "user", "content": user_message}]
            
            # Ограничение истории
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]
            
            # Запускаем агента
            result = await Runner.run(self.AI_assistant, input=input_messages, context=self.mcp_memory)
            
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
        """Стриминг-генератор - отдаем кусочки текста по мере их генерации.
        """
        logger.info(f"Начало stream для session_id: {session_id}")
        
        try:
            # Загружаем историю из MCP-памяти
            tool_result = await self.mcp_memory.call_tool(
                "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
            )
            
            # Проверка на наличие и корректность истории
            if not tool_result.content or not isinstance(tool_result.content[0].text, str):
                logger.warning("История не найдена или имеет некорректный формат")
                history = []
            else:
                history = json.loads(tool_result.content[0].text)
            
            messages = []
            for record in history:
                raw_user = record["customer_message"]
                customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
                raw_asst = record["assistant_response"]
                assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
                messages.extend([customer_msg, assistant_msg])
            
            # Добавляем новое сообщение пользователя
            input_messages = messages + [{"role": "user", "content": query}]
            
            # Ограничение истории
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]
            
            # Запускаем стриминг
            full_text = ""
            result = Runner.run_streamed(self.AI_assistant, input=input_messages, context=self.mcp_memory)
            async for event in result.stream_events():
                if event.type == "run_item_stream_event":
                    if event.item.type == "tool_output_item" and event.item.tool_name == "ask_consultant":
                        tool_result = event.item.output
                        async for chunk in self.ask_consultant_tool.run(query=tool_result, session_id=session_id):
                            full_text += chunk
                            yield {"is_task_complete": False, "updates": chunk, "content": None}
                    elif event.item.type == "text_item":
                        chunk = event.item.text
                        full_text += chunk
                        yield {"is_task_complete": False, "updates": chunk, "content": None}
                    else:
                        logger.warning(f"Необработанный тип события: {event.item.type}")
            
            # Финальное событие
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