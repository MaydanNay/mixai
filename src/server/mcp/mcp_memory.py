# src/server/mcp/mcp_memory.py

import json
import logging
from mcp import Tool
from mcp.types import TextContent
from agents.mcp.server import MCPServer, CallToolResult

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.database.db_project_history import get_bot_user_messages
from src.database.db_queries_history import get_bot_customer_messages

async def insert_bot_customers(
    business_id: str,
    business_name: str,
    agent_id: str,
    customer_id: str, 
    assistant_response: dict
):
    try:
        assistant_response_json = json.dumps(assistant_response, ensure_ascii=False, default=str)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                business_id, business_name, agent_id, customer_id, assistant_response
            ) VALUES ($1, $2, $3, $4, $5::jsonb)
            ON CONFLICT (business_id, customer_id) 
            DO UPDATE
                SET business_name = EXCLUDED.business_name,
                    agent_id = EXCLUDED.agent_id,
                    assistant_response = EXCLUDED.assistant_response,
                    updated_at = CURRENT_TIMESTAMP
        ''', params=(business_id, business_name, agent_id, customer_id, assistant_response_json))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")
      
        
class MemoryServer(MCPServer):
    """MCP-сервер для хранения и выдачи истории диалога"""
    def __init__(self, agent_id: str, customer_id: str = None):
        self._name = "MemoryServer"
        self.agent_id = agent_id
        self.customer_id = customer_id

    @property
    def name(self) -> str:
        return self._name

    # Подключение к серверу
    async def connect(self):
        pass

    # Очистка ресурсов сервера
    async def cleanup(self):
        pass

    async def list_tools(self, run_context=None, agent=None, **kwargs):
        return [
            Tool(
                name="get_memory",
                description="Получить историю диалога JSON-строкой",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "agent_id": {"type": "string"},
                        "thread_id": {"type": ["string","null"]},
                        "customer_id": {"type": "string"}
                    },
                    "required": ["business_id","customer_id"]
                }
            ),
            Tool(
                name="save_memory",
                description="Сохранить сообщение пользователя и ответ ассистента",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "agent_id": {"type": "string"},
                        "thread_id": {"type": ["string","null"]},
                        "customer_id": {"type": "string"},
                        "user_message": {"type": "string"},
                        "assistant_message": {"type": "string"}
                    },
                    "required": ["business_id", "customer_id", "user_message", "assistant_message"]
                }
            ),
        ]


    def get_prompt(self, prompt_id: str | None = None, *args, **kwargs):
        """Возвращает prompt (строку) по id или None.
        Сейчас — заглушка: логируем вызов и возвращаем None.
        При необходимости заменить на чтение из БД/файла.
        """
        try:
            logging.debug("MemoryServer.get_prompt called prompt_id=%r", prompt_id)
        except Exception:
            pass
        return None


    def list_prompts(self, *args, **kwargs):
        """Возвращает список доступных prompt'ов.
        Сейчас — заглушка: пустой список.
        """
        try:
            logging.debug("MemoryServer.list_prompts called")
        except Exception:
            pass
        return []


    async def call_tool(self, tool_name: str, parameters: dict) -> CallToolResult:
        try:
            if tool_name == "get_memory":
                business_id = parameters.get("business_id")
                business_name = parameters.get("business_name")
                agent_id = parameters.get("agent_id")
                thread_id = parameters.get("thread_id")
                customer_id = parameters.get("customer_id")
                project_id = parameters.get("project_id")
                if not business_id or not customer_id:
                    return CallToolResult(
                        content=[TextContent(type="text", text="Ошибка: отсутствует customer_id")],
                        isError=True
                    )
            
                # Получаем историю из БД
                if project_id:
                    raw_history = await get_bot_user_messages(
                        business_id = business_id, 
                        agent_id = agent_id, 
                        thread_id = thread_id,
                        project_id = project_id
                    )
                else:
                    raw_history = await get_bot_customer_messages(
                        business_id = business_id, 
                        agent_id = agent_id, 
                        thread_id = thread_id,
                        customer_id = customer_id
                    )

                # Преобразуем datetime в строку ISO
                safe_history = []
                for rec in raw_history:
                    rec_copy = dict(rec)
                    created = rec_copy.get("created_at")
                    if created is not None:
                        try:
                            rec_copy["created_at"] = created.isoformat()
                        except Exception:
                            rec_copy["created_at"] = str(created)
                    safe_history.append(rec_copy)
                
                return CallToolResult(
                    content=[TextContent(type="text", text=json.dumps(safe_history, ensure_ascii=False, default=str))]
                )

            if tool_name == "save_memory":
                business_id = parameters.get("business_id")
                project_id = parameters.get("project_id")
                agent_id = parameters.get("agent_id")
                agent_service = parameters.get("agent_service")
                thread_id = parameters.get("thread_id")
                customer_id = parameters.get("customer_id")
                customer_name = parameters.get("customer_name")
                user_msg = parameters.get("user_message")
                assistant_msg = parameters.get("assistant_message")
                agent_name = parameters.get("agent_name")
                if not (business_id and customer_id and user_msg and assistant_msg):
                    return CallToolResult(content=[TextContent(type="text", text="Ошибка: отсутствуют обязательные поля")], isError=True)

                logging.info(f"Сохраняем: agent_id={agent_id}, customer_id={customer_id}, user_msg={user_msg}, assistant_msg={assistant_msg}")

                # Сохраняем в БД
                await insert_bot_customers(business_id, business_name, agent_id, customer_id, assistant_msg)
                
                if project_id:
                    await bot_db.insert_bot_user_messages(
                        business_id = business_id,
                        business_name = business_name,
                        agent_id = agent_id,
                        service = "ws",
                        thread_id = thread_id,
                        customer_id = customer_id,
                        assistant_response = {"role": "assistant", "content": assistant_msg},
                        business_response = None
                    )
                else:
                    await bot_db.insert_bot_customer_messages(
                        business_id = business_id,
                        business_name = business_name,
                        agent_id = agent_id,
                        thread_id = thread_id,
                        customer_id = customer_id,
                        assistant_response = {"role": "assistant", "content": assistant_msg},
                        business_response = None
                    )
                return CallToolResult(content=[TextContent(type="text", text="ok")])
        except Exception as e:
            logging.exception("MemoryServer.call_tool error")
            return CallToolResult(content=[TextContent(type="text", text=str(e))], isError=True)

        return CallToolResult(content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")], isError=True)