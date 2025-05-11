import json
import logging
from mcp import Tool
from mcp.types import TextContent
from pydantic import ValidationError
from agents.mcp.server import MCPServer, CallToolResult

from src.modules.bots.models.order_data import OrderData
from src.modules.connections.cache.get_cache import get_cache
from src.modules.bots.tools.search_bouquet import get_bouquet_by_title
from src.modules.bots.tools.order_data_collection import order_data_collection

from src.modules.connections.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.pasiflora.tools.order_data_collection import tool_order_data_collection

class PasifloraServer(MCPServer):
    def __init__(self, agent_id: str, customer_id: str, access_token: str):
        self._name = "PasifloraServer"
        self._cached_tools = None
        self.agent_id = agent_id
        self.customer_id = customer_id
        self.access_token = access_token

        # Инструменты для MCPServer
        self.tools = (
            tool_get_showcase +
            tool_get_specifications +
            tool_get_items + 
            tool_order_data_collection
        )

    @property
    def name(self) -> str:
        return self._name

    # Подключение к серверу (пока пустое)
    async def connect(self):
        pass

    # Очистка ресурсов сервера (пока пустое)
    async def cleanup(self):
        pass

    async def list_tools(self):
        """Список функций
        """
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
                        description=fn.get("description", ""),
                        inputSchema=schema
                    )
                )
        return self._cached_tools


    async def call_tool(self, tool_name: str, parameters: dict):
        """Выполняет вызов инструмента
        """
        self._current_tool = tool_name
        logging.info(f"Вызов инструмента: {tool_name} с параметрами: {json.dumps(parameters, ensure_ascii=False, indent=4)}")
        
        if tool_name == "get_showcase":
            output = await get_cache.get_showcase()
            self._last_bouquet_list = output
            content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
            # logging.info(f"Ответ get_bouquets: {json.dumps(output, indent=4, ensure_ascii=False)}")
            return CallToolResult(content=content)
        
        if tool_name == "get_specifications":
            output = await get_cache.get_specifications()
            self._last_bouquet_list = output
            content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
            # logging.info(f"Ответ get_specifications: {json.dumps(output, indent=4, ensure_ascii=False)}")
            return CallToolResult(content=content)
        
        if tool_name == "get_items":
            category = parameters.get("category")
            if not category:
                return CallToolResult(error="Отсутствует обязательный параметр 'category'")
            
            # Получаем данные товарах по категории товаров
            output = await get_cache.get_items(category=category)
            content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
            # logging.info(f"Ответ get_items: {json.dumps(output, ensure_ascii=False)}")
            return CallToolResult(content=content)
        
        # Оформление заказа с автозаполнением
        if tool_name == "order_data_collection":
            bouquet_info = await get_bouquet_by_title( 
                bouquet_title=parameters.get("bouquet_title")
            )
            logging.info(f"bouquet_info mcp_pasiflora: {bouquet_info}")

            bouquet_id = bouquet_info.get("bouquet_id")
            bouquet_title = bouquet_info.get("bouquet_title")
            bouquet_type = bouquet_info.get("bouquet_type")
            params = {
                "agent_id": self.agent_id,
                "bouquet_id": bouquet_id,
                "bouquet_title": bouquet_title,
                "bouquet_type": bouquet_type,
                "bouquet_quantity": parameters.get("bouquet_quantity"),
                "bouquet_price": parameters.get("bouquet_price"),
                "variant_bouquet_title": parameters.get("variant_bouquet_title"),
                "variant_bouquet_data": parameters.get("variant_bouquet_data"),
                "additional_product_name": parameters.get("additional_product_name", ""),
                "additional_product_quantity": parameters.get("additional_product_quantity", 0),
                "additional_product_price": parameters.get("additional_product_price", 0.0),
                "description_order": parameters.get("description_order", ""),
                "delivery": parameters.get("delivery", False),
                "delivery_address": parameters.get("delivery_address", ""),
                "delivery_street": parameters.get("delivery_street", ""),
                "delivery_house": parameters.get("delivery_house", ""),
                "delivery_building": parameters.get("delivery_building", ""),
                "delivery_apartment": parameters.get("delivery_apartment", ""),
                "delivery_comments": parameters.get("delivery_comments", ""),
                "delivery_contact": parameters.get("delivery_contact", ""),
                "delivery_phone": parameters.get("delivery_phone", ""),
                "delivery_datetime": parameters.get("delivery_datetime", ""),
                "total_cost": parameters.get("total_cost"),
                "customer_name": parameters.get("customer_name", ""),
                "customer_phone": parameters.get("customer_phone", ""),
                "customer_gender": parameters.get("customer_gender", ""),
                "customer_instagram": parameters.get("customer_instagram", ""),
            }
            try:
                order_model = OrderData(**params)
            except ValidationError as e:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Ошибка данных: {e}", ensure_ascii=False)],
                    isError=True
                )

            # Вызов бизнес-функции
            output = await order_data_collection(order_model)
            content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
            logging.info(f"Ответ от функции {tool_name}: {json.dumps(output, ensure_ascii=False, indent=4)}")
            return CallToolResult(content=content)

        # Неизвестный инструмент
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(f"Неизвестный инструмент: {tool_name}"), ensure_ascii=False)],
            isError=True
        )
    












# import json
# import logging
# from mcp import Tool
# from mcp.types import TextContent
# from pydantic import ValidationError
# from agents.mcp.server import MCPServer, CallToolResult

# from src.modules.bots.models.order_data import OrderData
# from src.modules.connections.cache.get_cache import get_cache
# from src.modules.bots.tools.search_bouquet import get_bouquet_by_title
# from src.modules.bots.tools.order_data_collection import order_data_collection

# from src.modules.connections.pasiflora.tools.get_items import tool_get_items
# from src.modules.connections.pasiflora.tools.get_showcase import tool_get_showcase
# from src.modules.connections.pasiflora.tools.get_specifications import tool_get_specifications
# from src.modules.connections.pasiflora.tools.order_data_collection import tool_order_data_collection

# class PasifloraServer(MCPServer):
#     def __init__(self, agent_id: str, customer_id: str, access_token: str):
#         self._name = "PasifloraServer"
#         self._cached_tools = None
#         self.agent_id = agent_id
#         self.customer_id = customer_id
#         self.access_token = access_token

#         # Инструменты для MCPServer
#         self.tools = (
#             tool_get_showcase +
#             tool_get_specifications +
#             tool_get_items + 
#             tool_order_data_collection
#         )

#         # Словарь для сопоставления имен инструментов и функций
#         self._tool_functions = {
#             "get_showcase": self._get_showcase,
#             "get_specifications": self._get_specifications,
#             "get_items": self._get_items,
#             "order_data_collection": self._order_data_collection,
#         }

#     @property
#     def name(self) -> str:
#         return self._name

#     async def connect(self):
#         """Подключение к серверу"""
#         pass

#     async def cleanup(self):
#         """Очистка ресурсов сервера"""
#         pass

#     async def list_tools(self):
#         """Список функций.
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

#     async def call_tool(self, tool_name: str, parameters: dict):
#         """Выполняет вызов инструмента.
#         """
#         self._current_tool = tool_name
#         logging.info(f"Вызов инструмента: {tool_name} с параметрами: {json.dumps(parameters, ensure_ascii=False, indent=4)}")
        
#         tool_function = self._tool_functions.get(tool_name)
#         if tool_function:
#             return await tool_function(parameters)
#         else:
#             return CallToolResult(
#                 content=[TextContent(type="text", text=json.dumps(f"Неизвестный инструмент: {tool_name}"), ensure_ascii=False)],
#                 isError=True
#             )

#     async def _get_showcase(self, parameters: dict):
#         output = await get_cache.get_showcase()
#         self._last_bouquet_list = output
#         content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
#         return CallToolResult(content=content)

#     async def _get_specifications(self, parameters: dict):
#         output = await get_cache.get_specifications()
#         self._last_bouquet_list = output
#         content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
#         return CallToolResult(content=content)

#     async def _get_items(self, parameters: dict):
#         category = parameters.get("category")
#         if not category:
#             return CallToolResult(error="Отсутствует обязательный параметр 'category'")
#         output = await get_cache.get_items(category=category)
#         content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
#         return CallToolResult(content=content)

#     async def _order_data_collection(self, parameters: dict):
#         bouquet_info = await get_bouquet_by_title(bouquet_title=parameters.get("bouquet_title"))
#         logging.info(f"bouquet_info mcp_pasiflora: {bouquet_info}")

#         bouquet_id = bouquet_info.get("bouquet_id")
#         bouquet_title = bouquet_info.get("bouquet_title")
#         bouquet_type = bouquet_info.get("bouquet_type")
#         params = {
#             "agent_id": self.agent_id,
#             "bouquet_id": bouquet_id,
#             "bouquet_title": bouquet_title,
#             "bouquet_type": bouquet_type,
#             "bouquet_quantity": parameters.get("bouquet_quantity"),
#             "bouquet_price": parameters.get("bouquet_price"),
#             "variant_bouquet_title": parameters.get("variant_bouquet_title"),
#             "variant_bouquet_data": parameters.get("variant_bouquet_data"),
#             "additional_product_name": parameters.get("additional_product_name", ""),
#             "additional_product_quantity": parameters.get("additional_product_quantity", 0),
#             "additional_product_price": parameters.get("additional_product_price", 0.0),
#             "description_order": parameters.get("description_order", ""),
#             "delivery": parameters.get("delivery", False),
#             "delivery_address": parameters.get("delivery_address", ""),
#             "delivery_street": parameters.get("delivery_street", ""),
#             "delivery_house": parameters.get("delivery_house", ""),
#             "delivery_building": parameters.get("delivery_building", ""),
#             "delivery_apartment": parameters.get("delivery_apartment", ""),
#             "delivery_comments": parameters.get("delivery_comments", ""),
#             "delivery_contact": parameters.get("delivery_contact", ""),
#             "delivery_phone": parameters.get("delivery_phone", ""),
#             "delivery_datetime": parameters.get("delivery_datetime", ""),
#             "total_cost": parameters.get("total_cost"),
#             "customer_name": parameters.get("customer_name", ""),
#             "customer_phone": parameters.get("customer_phone", ""),
#             "customer_gender": parameters.get("customer_gender", ""),
#             "customer_instagram": parameters.get("customer_instagram", ""),
#         }
#         try:
#             order_model = OrderData(**params)
#         except ValidationError as e:
#             return CallToolResult(
#                 content=[TextContent(type="text", text=f"Ошибка данных: {e}", ensure_ascii=False)],
#                 isError=True
#             )

#         output = await order_data_collection(order_model)
#         content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
#         logging.info(f"Ответ от функции order_data_collection: {json.dumps(output, ensure_ascii=False, indent=4)}")
#         return CallToolResult(content=content)