import json
import logging
from agents import Agent, Runner

from src.modules.bots.auto_lider.subagents import OpenAIAgents

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AI_consultant_auto_lider(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self, 
            agent_id: str = None, 
            access_token: str = None, 
            customer_id: str = None, 
            crm: str = None, 
            channel: str = None, 
            customer_name: str = None, 
            agent_name: str = "auto_lider"
        ):
        super().__init__(access_token=access_token, agent_id=agent_id, customer_id=customer_id)
        self.crm = crm
        self.channel = channel
        self.customer_name = customer_name
        self.agent_name = agent_name


    async def invoke(self, user_message: str, session_id: str) -> str:
        logger.info(f"[Consultant.invoke] START session={session_id!r}, user_message={user_message!r}")

        # Загрузка памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )

        # Построение истории
        history = json.loads(tool_result.content[0].text)
        if not tool_result.content:
            logger.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
            history = []
        else:
            raw = tool_result.content[0].text or ""
            if not raw.strip():
                history = []
            else:
                try:
                    history = json.loads(raw)
                except json.JSONDecodeError:
                    logger.warning(f"[Consultant.invoke] failed to parse memory JSON: {raw!r}, resetting history")
                    history = []

        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        # Собираем входящие сообщения
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 30:
            input_messages = input_messages[-30:]

        # Запускаем Runner
        try:
            result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)
        except Exception as e:
            logger.exception(f"[Consultant.invoke] Runner.run failed")
            raise

        # Сохранение истории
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


    async def invoke_for_user(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта.
        """
        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )
        logger.info(tool_result)
        # Преобразуем в список
        history = json.loads(tool_result.content[0].text)
        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        logging.info(messages)

        # Добавляем историю диалога и новое сообщение пользователя
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 100:
            input_messages = input_messages[-100:]

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

        # Сохраняем историю диалога
        await self.mcp_memory.call_tool(
            "save_memory", {
                "session_id": session_id,
                "agent_service": self.channel,
                "customer_id": self.customer_id,
                "customer_name": self.customer_name,
                "user_message": user_message, 
                "assistant_message": result.final_output
            }
        )
        return result.final_output