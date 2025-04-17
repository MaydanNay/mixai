import json
import random
import logging
from mcp import Tool
from mcp.types import TextContent
from agents.mcp.server import MCPServer, CallToolResult

from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection
from src.modules.connections.instagram.send_message_instagram import send_message_user

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.crm.pasiflora.tools.order_data_collection import tool_order_data_collection

class FetchPasiflora(MCPServer):
    def __init__(self, name: str, bot_id: str, access_token: str, customer_id: str):
        self._name = name
        self._cached_tools = None

        self.bot_id = bot_id
        self.access_token = access_token
        self.customer_id = customer_id
        self.tools = tool_get_showcase + tool_get_specifications + tool_get_items + tool_order_data_collection
    
    @property
    def name(self) -> str:
        return self._name

    async def connect(self):
        pass

    async def cleanup(self):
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
        self._current_tool = tool_name
        if tool_name in ("get_showcase", "get_specifications"):
            output = await getattr(cache_pasiflora, tool_name)()
            self._last_bouquet_list = output
            self._last_tool = tool_name
            return CallToolResult(content=[TextContent(type="text", text=json.dumps(output))])
            logging.info(f"Вызов инструмента: {tool_name} с параметрами: {json.dumps(parameters, indent=4, ensure_ascii=False)}")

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
                logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, indent=4, ensure_ascii=False)}")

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
                logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, indent=4, ensure_ascii=False)}")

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
                logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, indent=4, ensure_ascii=False)}")
                
                return CallToolResult(content=content)
            
            elif tool_name == "order_data_collection":                
                random_message = random.choice([
                    "Сейчас, пару минут, оформлю заказ",
                    "Одну минуту, оформлю заказ",
                    "Одну минуточку, оформлю заказ", 
                    "Сейчас проверю, оформлю заказ", 
                    "Минуточку, уточню информацию, оформлю заказ", 
                    "Один момент, оформлю заказ", 
                    "Пожалуйста, подождите немного, я сейчас оформлю заказ", 
                    "Дайте мне пару минут, я оформлю заказ", 
                    "Пару минут, я оформлю заказ, скоро отвечу", 
                    "Один момент, быстро оформлю заказ", 
                ])
                await send_message_user(self.access_token, self.customer_id, random_message, None)

                # Автозаполнение из последнего списка
                params = parameters.copy()
                if not params.get("bouquet_id") and hasattr(self, "_last_bouquet_list"):
                    name = params.get("bouquet_title", "")
                    match = next((b for b in self._last_bouquet_list 
                                if b["name"] == name or str(b["id"]) == name), None)
                    if match:
                        params.update({
                            "bouquet_id": match["id"],
                            "bouquet_title": match["name"],
                            "bouquet_type": match["type"],
                        })
                # Проверка обязательных параметров
                for p in ("bouquet_id", "bouquet_title", "bouquet_type"):
                    if p not in params:
                        return CallToolResult(error=f"Нет параметра {p}")

                logging.info(f"Функция {tool_name}: {json.dumps(parameters, indent=4, ensure_ascii=False)}")
                
                # bouquet_title = parameters.get("bouquet_title", "").strip()
                # bouquet_result = await get_bouquet_by_name(bouquet_title)
                # if "error" in bouquet_result:
                #     return CallToolResult(error=bouquet_result["error"])

                # bouquet_id = bouquet_result["bouquet_id"]
                # bouquet_title = bouquet_result["bouquet_title"]
                # bouquet_type = bouquet_result["bouquet_type"]

                # required_params = ["bouquet_id", "bouquet_title", "bouquet_type"]
                # for param in required_params:
                #     if param not in parameters:
                #         return CallToolResult(error=f"Отсутствует обязательный параметр '{param}'")
                    
                output = await order_data_collection(
                    self.bot_id,
                    bouquet_id=parameters.get("bouquet_idget"),
                    bouquet_title=parameters.get("bouquet_title"),
                    bouquet_type=parameters.get("bouquet_type"),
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
                logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, indent=4, ensure_ascii=False)}")

                return CallToolResult(result=output)

            else:
                return CallToolResult(content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")],
                    isError=True
                )
        except Exception as e:
            return CallToolResult(content=[TextContent(type="text", text=str(e))],
                isError=True
            )






# class FetchPasiflora(MCPServer):
#     STATUS_MESSAGES = {
#         "get_showcase": [
#             "Сейчас проверю витрину, минуточку...",
#             "Сейчас, пару минут, проверю витрину",
#             "Одну минуту, проверю витрину",
#             "Одну минуточку, проверю витрину", 
#             "Сейчас проверю, проверю витрину", 
#             "Минуточку, уточню информацию, проверю витрину", 
#             "Один момент, проверю витрину", 
#             "Пожалуйста, подождите немного, я сейчас проверю витрину", 
#             "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
#             "Пару минут, я проверю витрину, скоро отвечу", 
#             "Один момент, быстро проверю витрину",
#         ],
#         "get_specifications": [
#             "Проверяю, какие букеты есть у нас...",
#             "Сейчас, пару минут, проверю какие букеты у нас есть",
#             "Одну минуту, проверю какие букеты есть у нас",
#             "Одну минуточку, проверю какие букеты есть", 
#             "Сейчас проверю, какие букеты есть", 
#             "Минуточку, уточню информацию какие букеты есть", 
#             "Один момент, проверю какие букеты есть", 
#             "Пожалуйста, подождите немного, я сейчас проверю какие букеты есть", 
#             "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
#             "Пару минут, я проверю какие букеты есть, скоро отвечу", 
#             "Один момент, проверю какие букеты есть",
#         ],
#         "get_items": [
#             "Собираю товары, чуть-чуть...",
#             "Сейчас, пару минут, проверю какие товары у нас есть",
#             "Одну минуту, проверю какие товары есть",
#             "Одну минуточку, проверю какие товары у нас есть", 
#             "Сейчас проверю, какие товары есть у нас", 
#             "Минуточку, проверю какие товары есть", 
#             "Один момент, проверю какие товары у нас есть", 
#             "Пожалуйста, подождите немного, я сейчас проверю какие товары у нас есть", 
#             "Дайте мне пару минут, я уточню какие товары есть", 
#             "Пару минут, я проверю какие товары есть, скоро отвечу", 
#             "Один момент, проверю какие товары у нас есть", 
#         ],
#         "order_data_collection": [
#             "Оформляю твой заказ, секунду...",
#             "Сейчас, пару минут, оформлю заказ",
#             "Одну минуту, оформлю заказ",
#             "Одну минуточку, оформлю заказ", 
#             "Сейчас проверю, оформлю заказ", 
#             "Минуточку, уточню информацию, оформлю заказ", 
#             "Один момент, оформлю заказ", 
#             "Пожалуйста, подождите немного, я сейчас оформлю заказ", 
#             "Дайте мне пару минут, я оформлю заказ", 
#             "Пару минут, я оформлю заказ, скоро отвечу", 
#             "Один момент, быстро оформлю заказ", 
#         ],
#     }

#     def __init__(self, name: str, bot_id: str, access_token: str, customer_id: str):
#         self._name = name
#         self._cached_tools = None
#         self.bot_id = bot_id
#         self.access_token = access_token
#         self.customer_id = customer_id

#         # Инструменты для регистрации MCP
#         self.tools = (
#             tool_get_showcase + tool_get_specifications +
#             tool_get_items + tool_order_data_collection
#         )

#     @property
#     def name(self) -> str:
#         return self._name

#     # Подключение к серверу (пока пустое)
#     async def connect(self):
#         pass

#     # Очистка ресурсов сервера (пока пустое)
#     async def cleanup(self):
#         pass

#     async def list_tools(self):
#         """
#         """
#         if self._cached_tools is None:
#             self._cached_tools = []
#             for tool_def in self.tools:
#                 fn = tool_def["function"]
#                 schema = fn.get("parameters", {})
#                 if not isinstance(schema, dict):
#                     schema = {}
#                 self._cached_tools.append(
#                     Tool(
#                         name=fn["name"],
#                         description=fn.get("description", ""),
#                         inputSchema=schema
#                     )
#                 )
#         return self._cached_tools

#     def _status_message(self, tool_name: str) -> str:
#         options = self.STATUS_MESSAGES.get(tool_name, [])
#         return random.choice(options) if options else ""

#     async def call_tool(self, tool_name: str, parameters: dict):
#         """
#         Выполняет вызов инструмента
#         """
#         self._current_tool = tool_name
#         logging.info(f"Вызов инструмента: {tool_name} с параметрами: {json.dumps(parameters, ensure_ascii=False, indent=4)}")

#         # Универсальная обработка carousel-инструментов
#         if tool_name in ("get_showcase", "get_specifications", "get_items"):
#             # Статус пользователю
#             status = self._status_message(tool_name)
#             if status:
#                 await send_message_user(self.access_token, self.customer_id, status, None)
             
#             # Выполнение вызова кеша
#             if tool_name == "get_items":
#                 category = parameters.get("category")
#                 if not category:
#                     return CallToolResult(error="Отсутствует обязательный параметр 'category'")
#                 output = await cache_pasiflora.get_items(category=category)
#             else:
#                 output = await getattr(cache_pasiflora, tool_name)()

#             # Сохраняем список букетов
#             if tool_name in ("get_showcase", "get_specifications"):
#                 self._last_bouquet_list = output

#             content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
#             logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, ensure_ascii=False, indent=4)}")
#             return CallToolResult(content=content)

#         # Оформление заказа с автозаполнением
#         elif tool_name == "order_data_collection":
#             # Отправляем уведомление пользователю
#             status = self._status_message(tool_name)
#             if status:
#                 await send_message_user(self.access_token, self.customer_id, status, None)

#             # Подготовка параметров
#             # params = {**parameters}
#             params = parameters.copy()

#             logging.info(f"params: {params}")

#             # Автоматическое заполнение из последнего списка
#             if not all(params.get(k) for k in ("bouquet_id", "bouquet_title", "bouquet_type")):
#                 if hasattr(self, "_last_bouquet_list"):
#                     choice = params.get("bouquet_title", "").lower()
#                     match = next((
#                         b for b in self._last_bouquet_list
#                         if choice in b.get("bouquet_title","").lower()
#                             or str(b.get("bouquet_id")) == choice
#                     ), None)
#                     if match:
#                         params["bouquet_id"] = match["bouquet_id"]
#                         params["bouquet_type"] = match["bouquet_type"]

#             # Проверяем, что всё заполнилось
#             for p in ("bouquet_id", "bouquet_title", "bouquet_type"):
#                 if not params.get(p):
#                     logging.info(f"Не хватает параметра '{p}'")
#                     return CallToolResult(
#                         content=[TextContent(type="text", text=f"Не хватает параметра '{p}'")],
#                         isError=True
#                     )
#             logging.info(f"Параметры для {tool_name}: {json.dumps(params, ensure_ascii=False)}")

#             # Вызов бизнес-функции
#             output = await order_data_collection(
#                 self.bot_id,
#                 # bouquet_id=params["bouquet_id"],
#                 # bouquet_title=params["bouquet_title"],
#                 # bouquet_type=params["bouquet_type"],
#                 bouquet_id=params.get("bouquet_id"),
#                 bouquet_title=params.get("bouquet_title"),
#                 bouquet_type=params.get("bouquet_type"),
#                 bouquet_quantity=params.get("bouquet_quantity"),
#                 bouquet_price=params.get("bouquet_price"),
#                 variant_bouquet_title=params.get("variant_bouquet_title"),
#                 variant_bouquet_data=params.get("variant_bouquet_data"),
#                 additional_product_name=params.get("additional_product_name"),
#                 additional_product_quantity=params.get("additional_product_quantity"),
#                 additional_product_price=params.get("additional_product_price"),
#                 description_order=params.get("description_order"),
#                 delivery=params.get("delivery"),
#                 delivery_address=params.get("delivery_address", ""),
#                 delivery_street=params.get("delivery_street", ""),
#                 delivery_house=params.get("delivery_house", ""),
#                 delivery_building=params.get("delivery_building", ""),
#                 delivery_apartment=params.get("delivery_apartment", ""),
#                 delivery_comments=params.get("delivery_comments", ""),
#                 delivery_contact=params.get("delivery_contact", ""),
#                 delivery_phone=params.get("delivery_phone", ""),
#                 delivery_datetime=params.get("delivery_datetime"),
#                 total_cost=params.get("total_cost"),
#                 customer_name=params.get("customer_name"),
#                 customer_phone=params.get("customer_phone"),
#                 customer_gender=params.get("customer_gender"),
#                 customer_instagram=params.get("customer_instagram")
#             )
#             logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, ensure_ascii=False, indent=4)}")
#             return CallToolResult(result=output)

#         # Неизвестный инструмент
#         return CallToolResult(
#             content=[TextContent(type="text", text=json.dumps(f"Неизвестный инструмент: {tool_name}"), ensure_ascii=False)],
#             isError=True
#         )