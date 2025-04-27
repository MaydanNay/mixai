import json
import logging
from agents import Agent, Runner

from src.modules.bots.agent.subagents import OpenAIAgents
from src.modules.bots.agent.agents_config import INSTRUCTION_BASE
from src.modules.bots.agent.run_instructions import BUSINESS_INFO, SYSTEM_INSTRUCTIONS_EN

logger = logging.getLogger(__name__)

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self, bot_id: str=None, access_token: str=None, customer_id: str=None, crm: str=None, tools: list=None):
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id, tools=tools)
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
                
                Если role="agent", отвечай кратко и по делу. Если role="user", предоставляй полную информацию с приветствием.            
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
            handoffs=[self.product_agent, self.order_agent],
        )


    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта.
        """
        logger.info(f"[Consultant.invoke] start — session_id={session_id}, user_message={user_message!r}")

        # 1) Загрузка истории
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )
        logger.info(f"[Consultant.invoke] memory loaded — {len(tool_result.content)} records")

        # 2) Подготовка сообщений
        history = json.loads(tool_result.content[0].text)
        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])
        logger.debug(f"[Consultant.invoke] built history, total messages: {len(messages)}")

        # 3) Собираем input_messages
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 30:
            input_messages = input_messages[-30:]
        logger.info(f"[Consultant.invoke] input_messages ready, count={len(input_messages)}")

        # 4) Запуск Runner
        try:
            result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)
        except Exception as e:
            logger.error(f"[Consultant.invoke] Runner.run error: {e}", exc_info=True)
            raise
        logger.info(f"[Consultant.invoke] Runner finished, output={result.final_output!r}")

        # 5) Сохранение истории
        await self.mcp_memory.call_tool(
            "save_memory", {
                "session_id": session_id,
                "customer_id": self.customer_id,
                "user_message": user_message,
                "assistant_message": result.final_output,
            }
        )
        logger.info(f"[Consultant.invoke] memory saved")

        return result.final_output



    # async def invoke(self, user_message: str, session_id: str) -> str:
    #     """Вызов агента AI-консультанта.
    #     """
    #     # Загружаем историю диалога из MCP-памяти
    #     tool_result = await self.mcp_memory.call_tool(
    #         "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
    #     )

    #     # Преобразуем в список
    #     history = json.loads(tool_result.content[0].text)
    #     messages = []
    #     for record in history:
    #         customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
    #         assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
    #         messages.extend([customer_msg, assistant_msg])

    #     # Добавляем историю диалога и новое сообщение пользователя
    #     input_messages = messages + [{"role": "user", "content": user_message}]
    #     if len(input_messages) > 30:
    #         input_messages = input_messages[-30:]

    #     # Запускаем агента с заданными входными данными
    #     result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

    #     # Сохраняем историю диалога
    #     await self.mcp_memory.call_tool(
    #         "save_memory", {
    #             "session_id": session_id,
    #             "customer_id": self.customer_id,
    #             "user_message": user_message, 
    #             "assistant_message": result.final_output
    #         }
    #     )
    #     return result.final_output