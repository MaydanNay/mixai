import json
import logging
import asyncio
from agents import Agent, Runner

from src.modules.bot.hooks.basic_hook import Hook
from src.modules.bot.AI_Consultant.agents import OpenAIAgents
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.bot.services.assistant_response_handler import assistant_response_handler
from src.modules.bot.AI_Consultant.run_instructions import BUSINESS_INFO, SYSTEM_INSTRUCTIONS_EN

class AI_consultant(OpenAIAgents):
    def __init__(self, bot_id: str, access_token: str, customer_id: str, crm: str = None, tools: list = None) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id, tools=tools)

        # Инициализируем свои атрибуты
        self.crm = crm

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name="AI-консультант",
            instructions= f"""{BUSINESS_INFO}
                {SYSTEM_INSTRUCTIONS_EN}
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
            handoffs=[self.ru_agent, self.kz_agent, self.product_agent, self.order_agent],
            hooks = Hook()
        )

    async def AIConsultant(self, user_message: str) -> str:
        """
        Основной обработчик AI-консультанта
        """
        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"customer_id": self.customer_id}
        )

        # Преобразуем в список
        history = json.loads(tool_result.content[0].text)
        messages = []
        for record in history:
            raw_user = record["customer_message"]
            customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
            raw_asst = record["assistant_response"]
            assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
            messages.extend([customer_msg, assistant_msg])

        # Добавляем историю диалога и новое сообщение пользователя
        input_messages = messages + [{"role": "user", "content": user_message}]

        logging.info(input_messages)

        # Ограничиваем историю диалога
        MAX_MESSAGES = 30
        if len(input_messages) > MAX_MESSAGES:
            input_messages = input_messages[-MAX_MESSAGES:]

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

        # Сохраняем историю диалога
        await self.mcp_memory.call_tool(
            "save_memory", {
                "customer_id": self.customer_id, 
                "user_message": user_message, 
                "assistant_message": result.final_output
            }
        )
        return result.final_output


    async def dispatch_user_message(self, content: str) -> list[str]:
        """
        Возвращает список фрагментов ответа ассистента
        """
        assistant_response: str = await asyncio.wait_for(self.AIConsultant(user_message=content), timeout=60)
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        # разбиваем на части
        assistant_messages = assistant_response_handler.process_and_split_block_response(
            assistant_response, max_length=999
        )
        # вернём только текст
        return [msg["text_response"] for msg in assistant_messages]
