import json
import logging
from typing import AsyncGenerator, Dict
from agents import Agent, Runner, ItemHelpers

from src.a2a.agent.agent_client import call_agent
from src.a2a.client import A2AClient, A2ACardResolver
from src.modules.bots.hooks.basic_hook import Hook
from src.modules.bots.AI_Consultant.agents import OpenAIAgents
from src.modules.bots.AI_Consultant.agents_config import INSTRUCTION_BASE
from src.modules.bots.AI_Consultant.run_instructions import BUSINESS_INFO, SYSTEM_INSTRUCTIONS_EN

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self, bot_id: str=None, access_token: str=None, customer_id: str=None, crm: str=None, tools: list=None):
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id, tools=tools)
        self.crm = crm

        # self.resolver = A2ACardResolver("http://localhost:8002/.well-known/agent.json")
        self.resolver = A2ACardResolver("https://mxr.kz/a2a/maydan/.well-known/agent.json")
        self.agent_b_card = self.resolver.get_agent_card()

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name="AI-консультант",
            instructions= f"""{BUSINESS_INFO}
                ## Задача главного агента  
                Ты должен вести диалог с пользователем строго на русском или казахском языке
                {SYSTEM_INSTRUCTIONS_EN}

                ## Основная инструкция
                {INSTRUCTION_BASE}
                
                Если role="agent", отвечай кратко и по делу. Если role="user", предоставляй полную информацию с приветствием.            
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
            handoffs=[self.product_agent, self.order_agent],
            hooks=Hook()
        )

    async def call_agent(self):
        response = await call_agent(
            agent_url=self.agent_b_card,
            text="Привет, как тебе эта задача?",
            session_id="sess123",
            task_id="task123"
        )
        logging.info("Ответ Агент 2:", response)


    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта.
        """
        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )

        # Преобразуем в список
        history = json.loads(tool_result.content[0].text)
        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        # Добавляем историю диалога и новое сообщение пользователя
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 30:
            input_messages = input_messages[-30:]

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

        # Сохраняем историю диалога
        await self.mcp_memory.call_tool(
            "save_memory", {
                "session_id": session_id,
                "customer_id": self.customer_id,
                "user_message": user_message, 
                "assistant_message": result.final_output
            }
        )
        return result.final_output


    async def stream(self, query: str, session_id: str) -> AsyncGenerator[Dict, None]:
        """Стриминг-генератор - отдаем кусочки текста по мере их генерации.
        """
        # if "помощник" in query.lower():
        #     async for chunk in call_agent(
        #         agent_url=self.agent_b_card,
        #         text=query,
        #         session_id=session_id,
        #         task_id="task_" + session_id
        #     ):
        #         yield {"is_task_complete": False, "updates": chunk, "content": None}
        #     yield {"is_task_complete": True, "updates": None, "content": None}
        # else:

        # Точно так же подгружаем историю из памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )

        # Точно также преобразуем в список
        history = json.loads(tool_result.content[0].text)
        messages = []
        for record in history:
            raw_user = record["customer_message"]
            customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
            raw_asst = record["assistant_response"]
            assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
            messages.extend([customer_msg, assistant_msg])

        # Точно также формируем input для Runner.stream
        input_messages = messages + [{"role": "user", "content": query}]
        if len(input_messages) > 30:
            input_messages = input_messages[-30:]

        # Запускаем стриминг из OpenAI (Runner.run_streamed)
        full_text = ""
        result = Runner.run_streamed(self.AIconsultant, input=input_messages, context=self.mcp_memory)
        async for event in result.stream_events():
            if event.type == "agent_updated_stream_event":
                logging.info(f"Хандофф: теперь агент - {event.new_agent.name}")
                continue
            if event.type == "run_item_stream_event" and hasattr(event.item, 'output'):
                chunk = ItemHelpers.text_message_output(event.item)
                if chunk:
                    full_text += chunk
                    yield {"is_task_complete": False, "updates": chunk, "content": None}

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