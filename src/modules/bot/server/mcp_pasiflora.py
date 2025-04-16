import json
import random
import logging
from mcp import Tool
from mcp.types import TextContent
from agents.mcp.server import MCPServer, CallToolResult

from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.connections.instagram.send_message_instagram import send_message_user

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications

def parameters_to_schema(parameters):
    properties = {}
    required = []
    for param in parameters:
        properties[param["name"]] = {"type": param["type"]}
        if param.get("description"):
            properties[param["name"]]["description"] = param["description"]
        required.append(param["name"])  # Предполагаем, что все параметры обязательны
    return {
        "type": "object",
        "properties": properties,
        "required": required
    }

class ToolsMCPServer(MCPServer):
    def __init__(self, name: str, bot_id: str, access_token: str, customer_id: str):
        self._name = name
        self._cached_tools = None

        self.bot_id = bot_id
        self.access_token = access_token
        self.customer_id = customer_id
        self.tools = tool_get_items + tool_get_showcase + tool_get_specifications
    
    @property
    def name(self) -> str:
        """Читаемое имя сервера"""
        return self._name

    async def connect(self):
        """Подключение к серверу (пока пустое)"""
        pass

    async def cleanup(self):
        """Очистка ресурсов сервера (пока пустое)"""
        pass

    async def list_tools(self):
        if self._cached_tools is None:
            self._cached_tools = []
            for tool_def in self.tools:
                fn = tool_def["function"]
                parameters = fn.get("parameters", [])
                schema = parameters_to_schema(parameters)
                self._cached_tools.append(
                    Tool(
                        name=fn["name"],
                        description=fn["description"],
                        inputSchema=schema
                    )
                )
        return self._cached_tools

    # async def list_tools(self):
    #     if self._cached_tools is None:
    #         self._cached_tools = []

    #         for tool_def in self.tools:
    #             fn = tool_def["function"]
    #             schema = fn.get("parameters", {})
    #             if not isinstance(schema, dict):
    #                 schema = {}
    #             self._cached_tools.append(
    #                 Tool(
    #                     name=fn["name"],
    #                     description=fn["description"],
    #                     inputSchema=schema
    #                 )
    #             )
    #     return self._cached_tools
    
    async def call_tool(self, tool_name: str, parameters: dict):
        """Выполняет вызов инструмента"""
        logging.info(f"Вызов инструмента: {tool_name} с параметрами: {parameters}")
        try:
            if tool_name == "get_showcase":
                random_message = random.choice([
                    "Сейчас, пару минут, проверю витрину",
                    "Одну минуту, проверю витрину",
                    "Сейчас проверю, проверю витрину"
                ])
                await send_message_user(self.access_token, self.customer_id, random_message, None)
                output = await cache_pasiflora.get_showcase()
                content = [TextContent(
                    type="text",
                    text=json.dumps(output, ensure_ascii=False)
                )]
                return CallToolResult(content=content)

            elif tool_name == "get_specifications":
                random_message = random.choice([
                    "Сейчас, пару минут, проверю какие букеты у нас есть",
                    "Одну минуту, проверю какие букеты есть",
                    "Сейчас проверю, какие букеты есть"
                ])
                await send_message_user(self.access_token, self.customer_id, random_message, None)
                output = await cache_pasiflora.get_specifications()
                content = [
                    TextContent(type="text", text=json.dumps(output, ensure_ascii=False))
                ]
                return CallToolResult(content=content)

            elif tool_name == "get_items":
                random_message = random.choice([
                    "Сейчас, пару минут, проверю какие товары у нас есть",
                    "Одну минуту, проверю какие товары есть",
                    "Сейчас проверю, какие товары есть у нас"
                ])
                await send_message_user(self.access_token, self.customer_id, random_message, None)
                
                category = parameters.get("category")
                if not category:
                    return CallToolResult(error="Отсутствует обязательный параметр 'category'")
                output = await cache_pasiflora.get_items(category=category)
                content = [TextContent(
                    type="text",
                    text=json.dumps(output, ensure_ascii=False)
                )]
                return CallToolResult(content=content)

            else:
                return CallToolResult(content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")],
                    isError=True
                )
        except Exception as e:
            return CallToolResult(content=[TextContent(type="text", text=str(e))],
                isError=True
            )
