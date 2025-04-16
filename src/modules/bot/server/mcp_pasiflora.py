import json
import random
import logging
from mcp import Tool
from mcp.types import TextContent
from agents.mcp.server import MCPServer, CallToolResult

from modules.bot.AI_Consultant.search_bouquet import process_bouquet_info
from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.connections.instagram.send_message_instagram import send_message_user

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications

class FetchPasiflora(MCPServer):
    def __init__(self, name: str, bot_id: str, access_token: str, customer_id: str):
        self._name = name
        self._cached_tools = None

        self.bot_id = bot_id
        self.access_token = access_token
        self.customer_id = customer_id
        self.tools = tool_get_items + tool_get_showcase + tool_get_specifications
    
    @property
    def name(self) -> str:
        """
        Читаемое имя сервера
        """
        return self._name

    async def connect(self):
        """
        Подключение к серверу (пока пустое)
        """
        pass

    async def cleanup(self):
        """
        Очистка ресурсов сервера (пока пустое)
        """
        pass

    async def list_tools(self):
        if self._cached_tools is None:
            self._cached_tools = []

            for tool_def in self.tools:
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
        """
        Выполняет вызов инструмента
        """
        logging.info(f"Вызов инструмента: {tool_name} с параметрами: {parameters}")
        try:
            if tool_name == "get_showcase":
                random_message = random.choice([
                    "Сейчас, пару минут, проверю витрину",
                    "Одну минуту, проверю витрину",
                    "Одну минуточку, проверю витрину", 
                    "Сейчас проверю, проверю витрину", 
                    "Минуточку, уточню информацию, проверю витрину", 
                    "Один момент, проверю витрину", 
                    "Пожалуйста, подождите немного, я сейчас проверю витрину", 
                    "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
                    "Пару минут, я проверю витрину, скоро отвечу", 
                    "Один момент, быстро проверю витрину", 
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
                    "Одну минуту, проверю какие букеты есть у нас",
                    "Одну минуточку, проверю какие букеты есть", 
                    "Сейчас проверю, какие букеты есть", 
                    "Минуточку, уточню информацию какие букеты есть", 
                    "Один момент, проверю какие букеты есть", 
                    "Пожалуйста, подождите немного, я сейчас проверю какие букеты есть", 
                    "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
                    "Пару минут, я проверю какие букеты есть, скоро отвечу", 
                    "Один момент, проверю какие букеты есть", 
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
                    "Одну минуточку, проверю какие товары у нас есть", 
                    "Сейчас проверю, какие товары есть у нас", 
                    "Минуточку, проверю какие товары есть", 
                    "Один момент, проверю какие товары у нас есть", 
                    "Пожалуйста, подождите немного, я сейчас проверю какие товары у нас есть", 
                    "Дайте мне пару минут, я уточню какие товары есть", 
                    "Пару минут, я проверю какие товары есть, скоро отвечу", 
                    "Один момент, проверю какие товары у нас есть", 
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
