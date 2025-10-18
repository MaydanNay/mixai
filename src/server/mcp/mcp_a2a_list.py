import json
import logging
from typing import Optional, Union, Dict, Any
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, Field
from mcp import JSONRPCRequest, JSONRPCResponse, Tool
from mcp.types import TextContent
from agents.mcp.server import MCPServer, CallToolResult

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Статический словарь агентов с единообразными ключами
agent_business: Dict[str, Dict[str, str]] = {
    "For You Flowers": {
        "business_name": "For You Flowers",
        "niche": "Цветочный магазин",
        "agent_name": "Агент-консультант цветочного магазина For You Flowers",
        "url": "https://mxr.kz/a2a/foryouflowers"
    },
    "Chernika": {
        "business_name": "Chernika",
        "niche": "Кафе и ресторан",
        "agent_name": "Агент-консультант кофейни Chernika",
        "url": "https://mxr.kz/a2a/chernika"
    },
    "Burbon": {
        "business_name": "Burbon",
        "niche": "Кафе и ресторан",
        "agent_name": "Агент-консультант кофейни Burbon",
        "url": "https://mxr.kz/a2a/burbon"
    }
}


app = FastAPI()

@app.post("/mcp", response_model=JSONRPCResponse)
async def mcp_endpoint(request: Request):
    payload = await request.json()
    req = JSONRPCRequest(**payload)
    res = JSONRPCResponse(id=req.id)
    try:
        if req.method == "determine_a2a_agent":
            user_text = req.params or {}
            agent_key = await _determine_a2a_agent(user_text.get("request", ""))
            res.result = agent_key

        elif req.method == "get_available_agents":
            res.result = list(agent_business.keys())
            
        elif req.method == "get_a2a_agent_url":
            name = (req.params or {}).get("agent_name")
            url = await _get_a2a_agent_url(name)
            res.result = url
        else:
            raise HTTPException(status_code=400, detail=f"Unknown method {req.method}")
    except HTTPException as e:
        res.error = {"code": e.status_code, "message": e.detail}
    except Exception as e:
        logger.exception("Internal error in MCP endpoint")
        res.error = {"code": 500, "message": str(e)}
    return res

# Логика работы инструментов
async def _determine_a2a_agent(request_text: str) -> Optional[str]:
    text = request_text.lower()
    # Поиск по точному названию бизнеса
    for key, info in agent_business.items():
        if info["business_name"].lower() in text:
            logger.info(f"Matched agent by name: {key}")
            return key
    # Определение ниши
    if any(word in text for word in ["цветы", "flower"]):
        niche = "Цветочный магазин"
    elif any(word in text for word in ["кофе", "cafe"]):
        niche = "Кафе и ресторан"
    else:
        return None
    # Первый подходящий по нише
    for key, info in agent_business.items():
        if info.get("niche") == niche:
            logger.info(f"Matched agent by niche: {key}")
            return key
    return None

async def _get_a2a_agent_url(agent_name: Optional[str]) -> str:
    if not agent_name or agent_name not in agent_business:
        raise HTTPException(status_code=404, detail="Agent not found")
    url = agent_business[agent_name]["url"]
    logger.info(f"Returning URL {url} for agent {agent_name}")
    return url

# MCPServer-класс для внутреннего подключения агентов
class A2AList(MCPServer):
    """MCP-сервер для списка всех A2A агентов
    """
    def __init__(self):
        self._name = "A2AList"

    @property
    def name(self) -> str:
        return self._name

    async def connect(self):
        # Инициализация ресурсов при старте
        logger.info("Connecting A2AList MCPServer...")

    async def cleanup(self):
        # Освобождение ресурсов при остановке
        logger.info("Cleaning up A2AList MCPServer...")

    async def list_prompts(self) -> list:
        return []

    async def get_prompt(self, prompt_id: str):
        return None
    
    async def list_tools(self,  run_context=None, agent=None, **kwargs):
        return [
            Tool(
                name="determine_a2a_agent",
                description="Определить имя агента по запросу пользователя",
                inputSchema={"type": "object", "properties": {"request": {"type": "string"}}, "required": ["request"]}
            ),
            Tool(
                name="get_available_agents",
                description="Получить список всех доступных агентов",
                inputSchema={"type": "object", "properties": {}, "required": []}
            ),
            Tool(
                name="get_a2a_agent_url",
                description="Получить URL агента по имени",
                inputSchema={"type": "object", "properties": {"agent_name": {"type": "string"}}, "required": ["agent_name"]}
            ),
        ]

    async def call_tool(self, tool_name: str, parameters: dict) -> CallToolResult:
        if tool_name == "determine_a2a_agent":
            key = await _determine_a2a_agent(parameters.get("request", ""))
            return CallToolResult(content=[TextContent(type="text", text=json.dumps({"agent_name": key}))])

        if tool_name == "get_available_agents":
            agents_list = list(agent_business.keys())
            return CallToolResult(content=[TextContent(type="text", text=json.dumps({"agents": agents_list}))])

        if tool_name == "get_a2a_agent_url":
            url = await _get_a2a_agent_url(parameters.get("agent_name"))
            return CallToolResult(content=[TextContent(type="text", text=json.dumps({"agent_url": url}))])

        # Неизвестный инструмент
        return CallToolResult(content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")], isError=True)
