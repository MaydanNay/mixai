import json
import logging
from mcp import Tool
from typing import Optional
from pydantic import BaseModel
from mcp.types import TextContent
from fastapi import HTTPException
from agents.mcp.server import MCPServer, CallToolResult

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Статичный словарь агентов
agent_business = {
    "For You Flowers": {
        "business_name": "For You Flowers",
        "business_niche": "Цветочный магазин",
        "agent_name": "Агент консультант цветочного магазина For You Flowers",
        "agent_card": "https://mxr.kz/a2a/foryouflowers"
    },
    "Chernika": {
        "business_name": "Chernika",
        "business_niche": "Кафе и ресторан",
        "agent_name": "Агент консультант кофейни Chernika",
        "agent_card": "https://mxr.kz/a2a/chernika"
    },
    "Burbon": {
        "business_name": "Burbon",
        "business_niche": "Кафе и ресторан",
        "agent_name": "Агент консультант кофейни Burbon",
        "agent_card": "https://mxr.kz/a2a/burbon"
    }
}

class DetermineRequest(BaseModel):
    request: str

class URLRequest(BaseModel):
    agent_name: str

class MCPResponse(BaseModel):
    jsonrpc: str = "2.0"
    result: Optional[str]
    id: Optional[int]

class A2AList(MCPServer):
    """MCP-сервер для хранения списка всех A2A агентов.
    """
    def __init__(self, bot_id: str, customer_id: str):
        self._name = "A2AList"

    @property
    def name(self) -> str:
        return self._name

    # Подключение к серверу
    async def connect(self):
        pass

    # Очистка ресурсов сервера
    async def cleanup(self):
        pass

    async def list_tools(self):
        return [
            Tool(
                name="determine_a2a_agentt",
                description="Получить историю диалога JSON-строкой",
                inputSchema={
                    "type": "object",
                    "properties": {"customer_id": {"type": "string"}},
                    "required": ["customer_id"]
                }
            ),
            Tool(
                name="save_memory",
                description="Сохранить сообщение пользователя и ответ ассистента",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string"},
                        "user_message": {"type": "string"},
                        "assistant_message": {"type": "string"},
                    },
                    "required": ["customer_id", "user_message", "assistant_message"]
                }
            ),
        ]
    
    async def call_tool(self, tool_name: str, parameters: dict) -> CallToolResult:
        if tool_name == "determine_a2a_agentt":
            # Возвращаем агенту JSON-строку
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps())]
            )

        if tool_name == "get_a2a_agent_url":

            # Подтверждение
            return CallToolResult(
                content=[TextContent(type="text", text="ok")]
            )
        return CallToolResult(
            content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")],
            isError=True
        )
    
    async def determine_a2a_agentt(body: DetermineRequest, id: Optional[int] = None):
        req_lower = body.request.lower()

        # Ищем по названию
        for agent_key, details in agent_business.items():
            if details["business_name"].lower() in req_lower:
                logger.info(f"Matched agent by name: {agent_key}")
                return MCPResponse(result=agent_key, id=id)

        # Ищем по нише
        if "цветы" in req_lower or "flower" in req_lower:
            niche = "Цветочный магазин"
        elif "кофе" in req_lower or "cafe" in req_lower:
            niche = "Кафе и ресторан"
        else:
            return MCPResponse(result=None, id=id)

        # Первый подходимщий
        for agent_key, details in agent_business.items():
            if details.get("business_niche") == niche:
                logger.info(f"Matched agent by niche: {agent_key}")
                return MCPResponse(result=agent_key, id=id)

        return MCPResponse(result=None, id=id)

    async def get_a2a_agent_url(body: URLRequest, id: Optional[int] = None):
        details = agent_business.get(body.agent_name)
        if not details:
            raise HTTPException(status_code=404, detail="Agent not found")
        url = details.get("agent_card")
        logger.info(f"Returning URL {url} for agent {body.agent_name}")
        return MCPResponse(result=url, id=id)