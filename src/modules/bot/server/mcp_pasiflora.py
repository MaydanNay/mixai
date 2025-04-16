import random
import logging
from agents.mcp.server import MCPServer, CallToolResult
from mcp import Tool
import json
from mcp.types import TextContent
from mcp.types import ImageContent


from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.bot.AI_Consultant.search_bouquet import get_bouquet_by_name
from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection
from src.modules.connections.instagram.send_message_instagram import send_message_user

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications

# Спецификация инструментов
tools_spec = [
    {
        "name": "get_showcase",
        "description": "Получить информацию о витрине магазина",
        "parameters": []
    },
    {
        "name": "get_specifications",
        "description": "Получить спецификации доступных букетов",
        "parameters": []
    },
    {
        "name": "get_items",
        "description": "Получить товары по указанной категории",
        "parameters": [
            {
                "name": "category",
                "type": "string",
                "description": "Категория товаров"
            }
        ]
    }
]

class ToolsMCPServer(MCPServer):
    def __init__(self, name: str, bot_id: str, access_token: str, customer_id: str):
        self._name = name
        self._cached_tools = None

        self.bot_id = bot_id
        self.access_token = access_token
        self.customer_id = customer_id
        # self.tools = tool_get_items + tool_get_showcase + tool_get_specifications
    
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

    # async def list_tools(self):
    #     """Возвращает список доступных инструментов с кэшированием"""
    #     if self._cached_tools is None:
    #         self._cached_tools = [
    #             Tool(
    #                 name=spec["name"],
    #                 description=spec["description"],
    #                 parameters=spec["parameters"]
    #             ) for spec in tools_spec
    #         ]
    #     return self._cached_tools

    async def list_tools(self):
        if self._cached_tools is None:
            self._cached_tools = []
            all_tools = tool_get_items + tool_get_showcase + tool_get_specifications

            for tool_def in all_tools:
                fn = tool_def["function"]
                schema = fn.get("parameters", {})
                if not isinstance(schema, dict):
                    schema = {}
                self._cached_tools.append(
                    Tool(
                        name=fn["name"],
                        description=fn["description"],
                        inputSchema=schema
                    )
                )
        return self._cached_tools
    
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
                # return json.dumps(output if not isinstance(output, set) else {"error": list(output)})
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
                # Упаковываем его в TextContent
                content = [
                    TextContent(type="text", text=json.dumps(output, ensure_ascii=False))
                ]
                # return json.dumps(output if not isinstance(output, set) else {"error": list(output)})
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
                # return json.dumps(output if not isinstance(output, set) else {"error": list(output)})
                content = [TextContent(
                    type="text",
                    text=json.dumps(output, ensure_ascii=False)
                )]
                return CallToolResult(content=content)

            else:
                # return json.dumps({"error": f"Неизвестный инструмент: {tool_name}"})
                # return CallToolResult(error=f"Неизвестный инструмент: {tool_name}")
                # Неизвестный инструмент
                return CallToolResult(content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")],
                    isError=True
                )
        except Exception as e:
            return CallToolResult(content=[TextContent(type="text", text=str(e))],
                isError=True
            )
