import json
import uuid
import logging
from typing import Any, Dict
from pydantic import BaseModel
from agents import Agent, Runner, FunctionTool, RunContextWrapper

from src.modules.bots.agent.subagents import OpenAIAgents
from src.modules.clients.agents.agent_client import call_agent
from src.modules.bots.handler.handler_agent_response import assistant_response_handler

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AskArgs(BaseModel):
    query: str

async def invoke_ask_consultant(ctx: RunContextWrapper[Dict[str, Any]], args_json: str) -> dict:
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
    
    # Возвращаем объект с флагом для прямой передачи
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

                Когда ты получаешь ответ от инструмента 'ask_consultant', ты должен передать этот ответ пользователю без изменений, не переформулируя и не добавляя интерпретацию.
                
                Например, если пользователь говорит "мне нужно цветы заказать",
                спроси его "мне поискать букет?", а после подтверждения отправь запрос консультанту: "какие у вас букеты есть?"
                и передай полученный список букетов пользователю точно в том виде, в котором он пришел от консультанта.
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[ask_consultant_tool],
        )


    async def invoke(self, user_message: str, session_id: str) -> str:
        try:
            # Получаем историю из памяти
            mem = await self.mcp_memory.call_tool(
                "get_memory",
                {"session_id": session_id, "customer_id": self.customer_id}
            )
            history = []
            if mem.content and isinstance(mem.content[0].text, str):
                history = json.loads(mem.content[0].text)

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

            # Передаём контекст с runtime_state
            runtime_state = {"agent_card_path": self.agent_card_path, "session_id": session_id}
            agent_response = await Runner.run(
                self.AI_assistant_sync,
                input=input_messages,
                context={"runtime_state": runtime_state}
            )
            logging.info(f"[invoke] agent_response:\n{json.dumps(agent_response, indent=2, ensure_ascii=False, default=str)}")

            logger.info(f"new_items: {json.dumps(agent_response.new_items, indent=3, ensure_ascii=False, default=str)}")
            
            # # Проверяем new_items на результат вызова ask_consultant
            # for item in agent_response.new_items:
            #     if item.type == "tool_call_output" and item.tool_name == "ask_consultant":
            #         direct_response = item.output
            #         if direct_response:
            #             return direct_response

            # Проверяем, был ли вызван ask_consultant, и извлекаем его вывод
            call_id = None
            for item in agent_response.new_items:
                if item.type == 'tool_call_item' and item.raw_item.name == 'ask_consultant':
                    call_id = item.raw_item.call_id
                    break

            if call_id:
                for item in agent_response.new_items:
                    if item.type == 'tool_call_output_item' and item.raw_item['call_id'] == call_id:
                        direct_response = item.output
                        # Сохраняем историю с прямым ответом
                        await self.mcp_memory.call_tool(
                            "save_memory",
                            {
                                "session_id": session_id,
                                "customer_id": self.customer_id,
                                "user_message": user_message,
                                "assistant_message": direct_response,
                            }
                        )
                        logger.info(f"invoke завершен успешно для session_id: {session_id}")
                        return direct_response

            # Сохраняем историю
            await self.mcp_memory.call_tool(
                "save_memory",
                {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": user_message,
                    "assistant_message": agent_response.final_output,
                }
            )
            logger.info(f"invoke завершен успешно для session_id: {session_id}")
            return agent_response.final_output
        except Exception as e:
            logger.error(f"Ошибка в invoke: {e}")
            return "Произошла ошибка. Попробуйте позже."