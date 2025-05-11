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

import datetime
from typing import Any, Dict, List, Set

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
        
        # Множество уже показанных пользователю элементов
        self.shown_ids = set()
        self._last_reset = datetime.datetime.now()
        self.lines: List[str] = []

    async def pick_and_format(self, entries, id_key, title_key, price_key, url_key, prefix=""):
        """Утилиты для выбора и форматирования
        """

        # Ленивый сброс раз в 24 ч
        now = datetime.datetime.now()
        if (now - self._last_reset) >= datetime.timedelta(hours=24):
            self.shown_ids.clear()
            self._last_reset = now

        # Фильтруем товары, исключая те, что уже были показаны
        new_items = [e for e in entries if str(e[id_key]) not in self.shown_ids]
            
        # Если новых товаров нет, сообщаем об этом
        if not new_items:
            return ["Новых товаров нет."]
        
        # Выбираем первые 3 новых товара
        picked = new_items[:3]
        
        # Сохраняем ID только тех товаров, которые показываем
        for e in picked:
            self.shown_ids.add(str(e[id_key]))
        
        # Форматируем информацию о товарах для вывода
        formatted = []
        for idx, e in enumerate(picked, 1):
            formatted.append(f"{prefix}{idx}. {e[title_key]} — {e[price_key]} ₸\n\n{(e[url_key][0] if isinstance(e[url_key], list) else e[url_key])}\n")
        return formatted
        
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
            # logging.info(f"Ответ get_bouquets: {json.dumps(output, indent=4, ensure_ascii=False)}")

            self._last_bouquet_list = output

            self.lines = await self.pick_and_format(
                entries=output,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls"
            )
            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
            return CallToolResult(content=content)
        
        if tool_name == "get_specifications":
            output = await get_cache.get_specifications()
            # logging.info(f"Ответ get_specifications: {json.dumps(output, indent=4, ensure_ascii=False)}")

            self._last_bouquet_list = output

            specs = [
                {
                    "bouquet_id": v.get("bouquet_id"),
                    "bouquet_title": v.get("bouquet_title"),
                    "bouquet_sale_amount": v.get("Максимальная цена"),
                    "images_urls": v.get("Изображение"),
                } for v in output.values()
            ]
            self.lines = await self.pick_and_format(
                entries=specs,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls"
            )
            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
            return CallToolResult(content=content)
        
        if tool_name == "get_items":
            category = parameters.get("category")
            if not category:
                return CallToolResult(error="Отсутствует обязательный параметр 'category'")
            
            # Получаем данные товарах по категории товаров
            output = await get_cache.get_items(category=category)
            # logging.info(f"Ответ get_items: {json.dumps(output, ensure_ascii=False)}")

            toys = []
            sweets = []
            for title, info in output.items():
                item = {
                    "id": info.get("ID"),
                    "title": title,
                    "price": info.get("Минимальная цена"),
                    "url": info.get("URL изображений"),
                }
                if info.get("Категория") == "Игрушки":
                    toys.append(item)
                elif info.get("Категория") == "Сладости":
                    sweets.append(item)

            self.lines = await self.pick_and_format(toys, "id", "title", "price", "url", prefix="Игрушка ")
            self.lines += await self.pick_and_format(sweets, "id", "title", "price", "url", prefix="Сладость ")

            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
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