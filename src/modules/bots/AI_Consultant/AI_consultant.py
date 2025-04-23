import json
from agents import Agent, Runner

from src.modules.bots.hooks.basic_hook import Hook
from src.modules.bots.AI_Consultant.agents import OpenAIAgents
from src.modules.bots.AI_Consultant.agents_config import INSTRUCTION_BASE
from src.modules.bots.AI_Consultant.run_instructions import BUSINESS_INFO, SYSTEM_INSTRUCTIONS_EN

class AI_consultant(OpenAIAgents):
    def __init__(self, bot_id: str, access_token: str, customer_id: str, crm: str = None, tools: list = None) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id, tools=tools)

        # Инициализируем свои атрибуты
        self.crm = crm

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name="AI-консультант",
            instructions= f"""{BUSINESS_INFO}
                ## Задача главного агента  
                Ты должен вести диалог с пользователем строго на русском или казахском языке
                {SYSTEM_INSTRUCTIONS_EN}

                ## Основная инструкция
                {INSTRUCTION_BASE}
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
            handoffs=[self.product_agent, self.order_agent],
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