import json
import uuid
import logging
from typing import Any, Dict
from pydantic import BaseModel
from agents import Agent, Runner, FunctionTool, RunContextWrapper

from src.modules.bots.agent.subagents import OpenAIAgents
from src.modules.clients.agents.agent_client import call_agent

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AskArgs(BaseModel):
    query: str

# Синхронная обёртка: собирает все чанки и возвращает строку
async def invoke_ask_consultant(ctx: RunContextWrapper[Dict[str, Any]], args_json: str) -> str:
    args = AskArgs.model_validate_json(args_json)
    runtime_state = ctx.context.get("runtime_state", {})
    agent_card_path = runtime_state.get("agent_card_path")
    session_id = runtime_state.get("session_id")
    if not agent_card_path or not session_id:
        raise RuntimeError("runtime_state должен содержать agent_card_path и session_id")

    task_id = str(uuid.uuid4())
    result = await call_agent(
        agent_b_card=agent_card_path,
        message=args.query,
        session_id=session_id,
        task_id=task_id,
    )
    logger.info(f"[invoke_ask_consultant] result: {json.dumps(result, indent=4, ensure_ascii=False, default=str)}")

    return result

# FunctionTool для invoke
ask_consultant_tool = FunctionTool(
    name="ask_consultant",
    description="Спросить у AI-консультанта о продуктах или оформить заказ и предоставить полную информацию пользователю",
    params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
    on_invoke_tool=invoke_ask_consultant,
)

class AI_assistant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self, bot_id: str = None, access_token: str = None, customer_id: str = None
    ) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id)

        self.agent_card_path = "https://mxr.kz/a2a/foryouflowers"

        # Agent для invoke
        self.AI_assistant_sync = Agent(
            name="AI-помощник",
            instructions="""
                Ты должен помогать пользователю с различными задачами в том числе с развитием его жизни, ты помощник навигатор.
                Если пользователь хочет заказать цветы или узнать о продуктах,
                обратись к AI-консультанту с помощью инструмента 'ask_consultant'.
                и передай полученный ответ пользователю.

                Например, если пользователь говорит "мне нужно цветы заказать",
                спроси его "мне поискать букет?", а после подтверждения и предоставь пользователю список букетов, полученный от консультанта
                отправь запрос консультанту: "какие у вас букеты есть?"
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[ask_consultant_tool],
        )

    async def invoke(self, user_message: str, session_id: str) -> str:
        try:
            # Получаем историю из памяти
            mem = await self.mcp_memory.call_tool("get_memory", {"session_id": session_id, "customer_id": self.customer_id})
            history = json.loads(mem.content[0].text) if mem.content and isinstance(mem.content[0].text, str) else []

            messages = []
            for record in history:
                raw_u = record["customer_message"]
                u = raw_u if isinstance(raw_u, dict) else json.loads(raw_u)
                raw_a = record["assistant_response"]
                a = raw_a if isinstance(raw_a, dict) else json.loads(raw_a)
                messages.extend([u, a])

            input_messages = messages + [{"role": "user", "content": user_message}]
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]

            runtime_state = {"agent_card_path": self.agent_card_path, "session_id": session_id}
            result = await Runner.run(
                self.AI_assistant_sync,
                input=input_messages,
                context={"runtime_state": runtime_state}
            )
            logging.info(f"[assistant] invoke -> result:{json.dumps(result, indent=2, ensure_ascii=False, default=str)}")

            # Если инструмент был вызван, возвращаем его ответ
            if result.tool_calls:
                for tool_call in result.tool_calls:
                    if tool_call.name == "ask_consultant":
                        logging.info(f"Returning tool output: {tool_call.output}")
                        return tool_call.output
            # Иначе возвращаем сгенерированный ответ
            logging.info(f"Returning final output: {result.final_output}")
            return result.final_output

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
        except Exception as e:
            logger.error(f"Ошибка в invoke: {e}")
            return "Произошла ошибка. Попробуйте позже."


    # async def invoke(self, user_message: str, session_id: str) -> str:
    #     try:
    #         # Получаем историю из памяти
    #         mem = await self.mcp_memory.call_tool(
    #             "get_memory",
    #             {"session_id": session_id, "customer_id": self.customer_id}
    #         )
    #         history = []
    #         if mem.content and isinstance(mem.content[0].text, str):
    #             history = json.loads(mem.content[0].text)

    #         messages = []
    #         for record in history:
    #             raw_u = record["customer_message"]
    #             u = raw_u if isinstance(raw_u, dict) else json.loads(raw_u)
    #             raw_a = record["assistant_response"]
    #             a = raw_a if isinstance(raw_a, dict) else json.loads(raw_a)
    #             messages.extend([u, a])

    #         input_messages = messages + [{"role": "user", "content": user_message}]
    #         if len(input_messages) > 30:
    #             input_messages = input_messages[-30:]

    #         # Передаём контекст с runtime_state
    #         runtime_state = {"agent_card_path": self.agent_card_path, "session_id": session_id}
    #         result = await Runner.run(
    #             self.AI_assistant_sync,
    #             input=input_messages,
    #             context={"runtime_state": runtime_state}
    #         )
    #         logging.info(f"[assistant] invoke -> result:{json.dumps(result, indent=2, ensure_ascii=False, default=str)}")

    #         # Сохраняем историю
    #         await self.mcp_memory.call_tool(
    #             "save_memory",
    #             {
    #                 "session_id": session_id,
    #                 "customer_id": self.customer_id,
    #                 "user_message": user_message,
    #                 "assistant_message": result.final_output,
    #             }
    #         )
    #         logger.info(f"invoke завершен успешно для session_id: {session_id}")
    #         return result.final_output
    #     except Exception as e:
    #         logger.error(f"Ошибка в invoke: {e}")
    #         return "Произошла ошибка. Попробуйте позже."