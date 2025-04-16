import json
import random
import logging
from agents.mcp.server import MCPServer, CallToolResult
from mcp import Tool

from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.bot.AI_Consultant.search_bouquet import get_bouquet_by_name
from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection
from src.modules.connections.instagram.send_message_instagram import send_message_user

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.crm.pasiflora.tools.order_data_collection import tool_order_data_collection

# Спецификация инструментов
tools_spec = tools_spec = [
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
    },
    {
        "name": "order_data_collection",
        "description": "Собрать данные для оформления заказа",
        "parameters": [
            {"name": "bouquet_name", "type": "string", "description": "Название букета"},
            {"name": "bouquet_quantity", "type": "integer", "description": "Количество букетов"},
            {"name": "bouquet_price", "type": "number", "description": "Цена букета"},
            {"name": "variant_bouquet_title", "type": "string", "description": "Название варианта букета"},
            {"name": "variant_bouquet_data", "type": "string", "description": "Данные варианта букета"},
            {"name": "additional_product_name", "type": "string", "description": "Название доп. продукта"},
            {"name": "additional_product_quantity", "type": "integer", "description": "Количество доп. продукта"},
            {"name": "additional_product_price", "type": "number", "description": "Цена доп. продукта"},
            {"name": "description_order", "type": "string", "description": "Описание заказа"},
            {"name": "delivery", "type": "boolean", "description": "Нужна ли доставка"},
            {"name": "delivery_address", "type": "string", "description": "Адрес доставки"},
            {"name": "delivery_street", "type": "string", "description": "Улица доставки"},
            {"name": "delivery_house", "type": "string", "description": "Дом доставки"},
            {"name": "delivery_building", "type": "string", "description": "Корпус доставки"},
            {"name": "delivery_apartment", "type": "string", "description": "Квартира доставки"},
            {"name": "delivery_comments", "type": "string", "description": "Комментарии к доставке"},
            {"name": "delivery_contact", "type": "string", "description": "Контактное лицо доставки"},
            {"name": "delivery_phone", "type": "string", "description": "Телефон для доставки"},
            {"name": "delivery_datetime", "type": "string", "description": "Дата и время доставки"},
            {"name": "total_cost", "type": "number", "description": "Общая стоимость"},
            {"name": "customer_name", "type": "string", "description": "Имя клиента"},
            {"name": "customer_phone", "type": "string", "description": "Телефон клиента"},
            {"name": "customer_gender", "type": "string", "description": "Пол клиента"},
            {"name": "customer_instagram", "type": "string", "description": "Instagram клиента"}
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
        # self.tools = tool_get_items + tool_get_showcase + tool_get_specifications + tool_order_data_collection
    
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
        """Возвращает список доступных инструментов с кэшированием"""
        if self._cached_tools is None:
            self._cached_tools = [
                Tool(
                    name=spec["name"],
                    description=spec["description"],
                    parameters=spec["parameters"]
                ) for spec in tools_spec
            ]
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
                return CallToolResult(result=output)

            elif tool_name == "get_specifications":
                random_message = random.choice([
                    "Сейчас, пару минут, проверю какие букеты у нас есть",
                    "Одну минуту, проверю какие букеты есть",
                    "Сейчас проверю, какие букеты есть"
                ])
                await send_message_user(self.access_token, self.customer_id, random_message, None)
                output = await cache_pasiflora.get_specifications()
                # return json.dumps(output if not isinstance(output, set) else {"error": list(output)})
                return CallToolResult(result=output)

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
                return CallToolResult(result=output)

            elif tool_name == "order_data_collection":
                random_message = random.choice([
                    "Сейчас, пару минут, оформлю заказ",
                    "Одну минуту, оформлю заказ",
                    "Сейчас проверю, оформлю заказ"
                ])
                await send_message_user(self.access_token, self.customer_id, random_message, None)

                bouquet_name = parameters.get("bouquet_name", "").strip()
                bouquet_result = await get_bouquet_by_name(bouquet_name)
                if "error" in bouquet_result:
                    # return json.dumps({"error": bouquet_result["error"]})
                    return CallToolResult(error=bouquet_result["error"])

                bouquet_id = bouquet_result["bouquet_id"]
                bouquet_name = bouquet_result["bouquet_name"]
                bouquet_type = bouquet_result["bouquet_type"]
                # required_params = ["bouquet_name", "bouquet_quantity", "bouquet_price"]
                # for param in required_params:
                #     if param not in parameters:
                #         return CallToolResult(error=f"Отсутствует обязательный параметр '{param}'")
                    
                output = await order_data_collection(
                    self.bot_id,
                    bouquet_id=bouquet_id,
                    bouquet_name=bouquet_name,
                    bouquet_type=bouquet_type,
                    bouquet_quantity=parameters.get("bouquet_quantity"),
                    bouquet_price=parameters.get("bouquet_price"),
                    variant_bouquet_title=parameters.get("variant_bouquet_title"),
                    variant_bouquet_data=parameters.get("variant_bouquet_data"),
                    additional_product_name=parameters.get("additional_product_name"),
                    additional_product_quantity=parameters.get("additional_product_quantity"),
                    additional_product_price=parameters.get("additional_product_price"),
                    description_order=parameters.get("description_order"),
                    delivery=parameters.get("delivery"),
                    delivery_address=parameters.get("delivery_address", ""),
                    delivery_street=parameters.get("delivery_street", ""),
                    delivery_house=parameters.get("delivery_house", ""),
                    delivery_building=parameters.get("delivery_building", ""),
                    delivery_apartment=parameters.get("delivery_apartment", ""),
                    delivery_comments=parameters.get("delivery_comments", ""),
                    delivery_contact=parameters.get("delivery_contact", ""),
                    delivery_phone=parameters.get("delivery_phone", ""),
                    delivery_datetime=parameters.get("delivery_datetime"),
                    total_cost=parameters.get("total_cost"),
                    customer_name=parameters.get("customer_name"),
                    customer_phone=parameters.get("customer_phone"),
                    customer_gender=parameters.get("customer_gender"),
                    customer_instagram=parameters.get("customer_instagram")
                )
                # return json.dumps(output if not isinstance(output, set) else {"error": list(output)})
                return CallToolResult(result=output)

            else:
                # return json.dumps({"error": f"Неизвестный инструмент: {tool_name}"})
                return CallToolResult(error=f"Неизвестный инструмент: {tool_name}")
        except Exception as e:
            return CallToolResult(error=f"Ошибка при вызове инструмента: {str(e)}")