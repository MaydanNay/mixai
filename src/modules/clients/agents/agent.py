import json
import logging
from typing import AsyncGenerator, Any, Dict, List
import uuid
import asyncio

from pydantic import BaseModel
from agents import Agent, Runner, FunctionTool, RunContextWrapper
from src.modules.bots.AI_Consultant.agents import OpenAIAgents
from src.a2a.agent.agent_client import call_agent

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AskArgs(BaseModel):
    query: str

# Асинхронный генератор для стриминга из AI-консультанта
async def invoke_ask_consultant(
    ctx: RunContextWrapper[Dict[str, Any]],
    args_json: str
) -> AsyncGenerator[str, None]:
    args = AskArgs.model_validate_json(args_json)
    runtime_state = ctx.context.get("runtime_state", {})
    agent_card_path = runtime_state.get("agent_card_path")
    session_id = runtime_state.get("session_id")
    if not agent_card_path or not session_id:
        raise RuntimeError("runtime_state должен содержать agent_card_path и session_id")

    task_id = str(uuid.uuid4())
    async for chunk in call_agent(
        agent_b_card=agent_card_path,
        message=args.query,
        session_id=session_id,
        task_id=task_id,
    ):
        yield chunk

# Синхронная обёртка: собирает все чанки и возвращает строку
async def invoke_ask_consultant_sync(
    ctx: RunContextWrapper[Dict[str, Any]],
    args_json: str
) -> str:
    chunks: List[str] = []
    async for chunk in invoke_ask_consultant(ctx, args_json):
        chunks.append(chunk)
        await asyncio.sleep(0)
    return "".join(chunks)

# FunctionTool для стриминга
ask_consultant_tool_stream = FunctionTool(
    name="ask_consultant",
    description="Спросить у AI-консультанта о продуктах или заказах (stream)",
    params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
    on_invoke_tool=invoke_ask_consultant,
)

# FunctionTool для invoke
ask_consultant_tool_sync = FunctionTool(
    name="ask_consultant",
    description="Спросить у AI-консультанта о продуктах или заказах (sync)",
    params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
    on_invoke_tool=invoke_ask_consultant_sync,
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

        # Полный путь к agent.json
        self.agent_card_path = "src/modules/bots/AI_Consultant/a2a/.well-known/agent.json"

        # Agent для invoke (sync)
        self.AI_assistant_sync = Agent(
            name="AI-помощник-sync",
            instructions="""
                Ты помощник навигатор. Если пользователь хочет заказать цветы или узнать о продуктах,
                сначала уточняй через инструмент 'ask_consultant', затем передавай результат пользователю.
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[ask_consultant_tool_sync],
        )

        # Agent для stream (async)
        self.AI_assistant_stream = Agent(
            name="AI-помощник-stream",
            instructions=self.AI_assistant_sync.instructions,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_memory],
            tools=[ask_consultant_tool_stream],
        )

    async def invoke(
        self,
        user_message: str,
        session_id: str
    ) -> str:
        logger.info(f"Начало invoke для session_id: {session_id}")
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
            result = await Runner.run(
                self.AI_assistant_sync,
                input=input_messages,
                context={"runtime_state": runtime_state}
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
        logger.info(f"Начало stream для session_id: {session_id}")
        try:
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

            input_messages = messages + [{"role": "user", "content": query}]
            if len(input_messages) > 30:
                input_messages = input_messages[-30:]

            runtime_state = {"agent_card_path": self.agent_card_path, "session_id": session_id}
            full_text = ""

            result = Runner.run_streamed(
                self.AI_assistant_stream,
                input=input_messages,
                context={"runtime_state": runtime_state}
            )

            async for event in result.stream_events():
                if event.type == "run_item_stream_event":
                    if event.item.type == "text_item":
                        chunk = event.item.text
                        full_text += chunk
                        yield {"is_task_complete": False, "updates": chunk, "content": None}
                    elif event.item.type == "tool_call_output_item" and event.item.tool_name == "ask_consultant":
                        async for sub in event.item.output:
                            full_text += sub
                            yield {"is_task_complete": False, "updates": sub, "content": None}
                    else:
                        logger.debug(f"Необработанное событие: {event.item.type}")

            await self.mcp_memory.call_tool(
                "save_memory",
                {
                    "session_id": session_id,
                    "customer_id": self.customer_id,
                    "user_message": query,
                    "assistant_message": full_text,
                }
            )
            yield {"is_task_complete": True, "updates": None, "content": full_text}
            logger.info(f"stream завершен успешно для session_id: {session_id}")
        except Exception as e:
            logger.error(f"Ошибка в stream: {e}")
            yield {"is_task_complete": True, "updates": None, "content": "Произошла ошибка. Попробуйте позже."}













# import json
# import logging
# from pathlib import Path
# from typing import AsyncGenerator, Any, Dict
# import uuid

# from pydantic import BaseModel
# from agents import Agent, Runner, FunctionTool, RunContextWrapper
# from src.modules.bots.AI_Consultant.agents import OpenAIAgents
# from src.a2a.agent.agent_client import call_agent

# # Настройка логирования
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# class AskArgs(BaseModel):
#     query: str

# # Функция-обработчик вызова AI-консультанта (возвращает поток)
# async def invoke_ask_consultant(ctx: RunContextWrapper[Any], args_json: str) -> AsyncGenerator[str, None]:
#     """Обёртка для call_agent: принимает JSON с {"query": "..."},
#     читает локальный agent.json и возвращает потоковый ответ.
#     """
#     args = AskArgs.model_validate_json(args_json)
#     agent_card_path = ctx.runtime_state.get("agent_card")
#     if not agent_card_path:
#         raise RuntimeError("Путь к agent_card не передан в контекст инструмента")
    
#     task_id = str(uuid.uuid4())
    
#     async for chunk in call_agent(
#         agent_b_card=agent_card_path,
#         message=args.query,
#         session_id=ctx.runtime_state.get("session_id"),
#         task_id=task_id,
#     ):
#         yield chunk


# # Создаём FunctionTool для AI-консультанта
# ask_consultant_tool = FunctionTool(
#     name="ask_consultant",
#     description="Спросить у AI-консультанта о продуктах или заказах",
#     params_json_schema={**AskArgs.model_json_schema(), "additionalProperties": False},
#     on_invoke_tool=invoke_ask_consultant,
# )


# class AI_assistant(OpenAIAgents):
#     SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

#     def __init__(self, bot_id: str = None, access_token: str = None, customer_id: str = None) -> None:
#         super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id)
        
#         # Конфигурируемый полный путь
#         self.agent_card = "src/modules/bots/AI_Consultant/a2a/.well-known/agent.json"
#         self.ask_consultant_tool = ask_consultant_tool

#         # Главный агент - AI-помощник
#         self.AI_assistant = Agent(
#             name="AI-помощник",
#             instructions="""
#                 Ты должен помогать пользователю с различными задачами в том числе с развитием его жизни, ты помощник навигатор
#                 Если пользователь хочет заказать цветы или узнать о продуктах,
#                 обратись к AI-консультанту с помощью инструмента 'ask_consultant_tool'.
#                 Например, если пользователь говорит "мне нужно цветы заказать",
#                 спроси его "мне поискать букет?", а после подтверждения
#                 отправь запрос консультанту: "какие у вас букеты есть?"
#             """,
#             model="gpt-4.1-nano",
#             mcp_servers=[self.mcp_memory],
#             tools=[self.ask_consultant_tool]
#         )

#     async def invoke(self, user_message: str, session_id: str) -> str:
#         """Вызов агента AI-помощника.
#         """
#         logger.info(f"Начало invoke для session_id: {session_id}")
        
#         try:
#             # Загружаем историю из MCP-памяти
#             tool_result = await self.mcp_memory.call_tool(
#                 "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
#             )
            
#             # Проверка на наличие и корректность истории
#             if not tool_result.content or not isinstance(tool_result.content[0].text, str):
#                 logger.warning("История не найдена или имеет некорректный формат")
#                 history = []
#             else:
#                 history = json.loads(tool_result.content[0].text)
            
#             messages = []
#             for record in history:
#                 raw_user = record["customer_message"]
#                 customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
#                 raw_asst = record["assistant_response"]
#                 assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
#                 messages.extend([customer_msg, assistant_msg])
            
#             # Добавляем новое сообщение пользователя
#             input_messages = messages + [{"role": "user", "content": user_message}]
            
#             # Ограничение истории
#             if len(input_messages) > 30:
#                 input_messages = input_messages[-30:]
            
#             # Запускаем агента
#             result = await Runner.run(self.AI_assistant, input=input_messages, context=self.mcp_memory)
            
#             # Сохраняем историю
#             await self.mcp_memory.call_tool(
#                 "save_memory", {
#                     "session_id": session_id,
#                     "customer_id": self.customer_id,
#                     "user_message": user_message,
#                     "assistant_message": result.final_output
#                 }
#             )
#             logger.info(f"invoke завершен успешно для session_id: {session_id}")
#             return result.final_output
#         except Exception as e:
#             logger.error(f"Ошибка в invoke: {e}")
#             return "Произошла ошибка. Попробуйте позже."

#     async def stream(self, query: str, session_id: str) -> AsyncGenerator[Dict, None]:
#         """Стриминг-генератор - отдаем кусочки текста по мере их генерации."""
#         logger.info(f"Начало stream для session_id: {session_id}")
        
#         try:
#             tool_result = await self.mcp_memory.call_tool(
#                 "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
#             )
#             if not tool_result.content or not isinstance(tool_result.content[0].text, str):
#                 logger.warning("История не найдена или имеет некорректный формат")
#                 history = []
#             else:
#                 history = json.loads(tool_result.content[0].text)
            
#             messages = []
#             for record in history:
#                 raw_user = record["customer_message"]
#                 customer_msg = raw_user if isinstance(raw_user, dict) else json.loads(raw_user)
#                 raw_asst = record["assistant_response"]
#                 assistant_msg = raw_asst if isinstance(raw_asst, dict) else json.loads(raw_asst)
#                 messages.extend([customer_msg, assistant_msg])
            
#             input_messages = messages + [{"role": "user", "content": query}]
#             if len(input_messages) > 30:
#                 input_messages = input_messages[-30:]
            
#             runtime_state = {"agent_card": self.agent_card, "session_id": session_id}
#             full_text = ""
#             result = Runner.run_streamed(self.AI_assistant, input=input_messages, context={"runtime_state": runtime_state})
#             async for event in result.stream_events():
#                 if event.type == "run_item_stream_event":
#                     if event.item.type == "text_item":
#                         chunk = event.item.text
#                         full_text += chunk
#                         yield {"is_task_complete": False, "updates": chunk, "content": None}
#                     elif event.item.type == "tool_output_item" and event.item.tool_name == "ask_consultant":
#                         async for consultant_chunk in event.item.output:
#                             full_text += consultant_chunk
#                             yield {"is_task_complete": False, "updates": consultant_chunk, "content": None}
#                     else:
#                         logger.warning(f"Необработанный тип события: {event.item.type}")
            
#             await self.mcp_memory.call_tool(
#                 "save_memory", {
#                     "session_id": session_id,
#                     "customer_id": self.customer_id,
#                     "user_message": query,
#                     "assistant_message": full_text
#                 }
#             )
#             yield {"is_task_complete": True, "updates": None, "content": full_text}
#             logger.info(f"stream завершен успешно для session_id: {session_id}")
#         except Exception as e:
#             logger.error(f"Ошибка в stream: {e}")
#             yield {"is_task_complete": True, "updates": None, "content": "Произошла ошибка. Попробуйте позже."}