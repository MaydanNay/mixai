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

        # Словарь для сопоставления имен инструментов и их функций
        self.tool_map = {
            "get_showcase": self._get_showcase,
            "get_specifications": self._get_specifications,
            "get_items": self._get_items,
            "order_data_collection": self._order_data_collection
        }

    async def pick_and_format(self, entries, id_key, title_key, price_key, url_key, prefix=""):
        """Утилита для выбора и форматирования элементов"""
        # Ленивый сброс раз в 24 часа
        now = datetime.datetime.now()
        if (now - self._last_reset) >= datetime.timedelta(hours=24):
            self.shown_ids.clear()
            self._last_reset = now

        # Проверка, что entries — это список словарей
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            logging.error(f"Неверный формат данных в entries: {entries}")
            return ["Ошибка: данные должны быть списком словарей."]

        # Фильтруем товары, исключая уже показанные
        new_items = [e for e in entries if str(e.get(id_key)) not in self.shown_ids]
        
        # Если новых товаров нет, сообщаем об этом
        if not new_items:
            return ["Новых товаров нет."]
        
        # Выбираем первые 3 новых товара
        picked = new_items[:3]
        
        # Сохраняем ID показанных товаров
        for e in picked:
            self.shown_ids.add(str(e.get(id_key)))
        
        # Форматируем информацию о товарах
        formatted = []
        for idx, e in enumerate(picked, 1):
            # Проверяем наличие всех ключей
            if all(key in e for key in [title_key, price_key, url_key]):
                title = e.get(title_key)
                price = e.get(price_key)
                url = e.get(url_key)
                if isinstance(url, list):
                    url = url[0] if url else ""
                formatted.append(f"{prefix}{idx}. {title} — {price} ₸\n\n{url}\n")
            else:
                logging.warning(f"Недостающие ключи в элементе: {e}")
                formatted.append(f"{prefix}{idx}. Данные неполные\n")
        return formatted
        
    @property
    def name(self) -> str:
        return self._name

    async def connect(self):
        """Подключение к серверу (пока пустое)"""
        pass

    async def cleanup(self):
        """Очистка ресурсов сервера (пока пустое)"""
        pass

    async def list_tools(self):
        """Возвращает список доступных инструментов"""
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
        """Выполняет вызов указанного инструмента"""
        logging.info(f"Вызов инструмента: {tool_name} с параметрами: {json.dumps(parameters, ensure_ascii=False, indent=4)}")
        
        if tool_name in self.tool_map:
            try:
                output = await self.tool_map[tool_name](parameters)
                return output
            except Exception as e:
                logging.error(f"Ошибка при вызове инструмента {tool_name}: {str(e)}")
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Ошибка: {str(e)}")],
                    isError=True
                )
        else:
            return CallToolResult(
                content=[TextContent(type="text", text=f"Неизвестный инструмент: {tool_name}")],
                isError=True
            )

    async def _get_showcase(self, parameters: dict):
        """Получение витрины товаров"""
        output = await get_cache.get_showcase()
        logging.info(f"Ответ get_showcase: {json.dumps(output, ensure_ascii=False, indent=4)}")
        
        if not isinstance(output, dict):
            raise ValueError("Ожидался словарь букетов, получен неверный тип данных")
        
        # Преобразуем словарь в список словарей, добавляя название букета как поле
        bouquet_list = [
            {**value, "bouquet_title": key}
            for key, value in output.items()
        ]
        
        self._last_bouquet_list = bouquet_list
        self.lines = await self.pick_and_format(
            entries=bouquet_list,
            id_key="bouquet_id",
            title_key="bouquet_title",
            price_key="Стоимость",
            url_key="Изображение"
        )
        content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
        return CallToolResult(content=content)

    async def _get_specifications(self, parameters: dict):
        """Получение спецификаций товаров"""
        output = await get_cache.get_specifications()
        logging.info(f"Ответ get_specifications: {json.dumps(output, ensure_ascii=False, indent=4)}")
        
        if not isinstance(output, dict):
            raise ValueError("Ожидался словарь спецификаций, получен неверный тип данных")
        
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

    async def _get_items(self, parameters: dict):
        """Получение товаров по категории"""
        category = parameters.get("category")
        if not category:
            return CallToolResult(error="Отсутствует обязательный параметр 'category'")
        
        output = await get_cache.get_items(category=category)
        logging.info(f"Ответ get_items: {json.dumps(output, ensure_ascii=False, indent=4)}")
        
        if not isinstance(output, dict):
            raise ValueError("Ожидался словарь товаров, получен неверный тип данных")
        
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

    async def _order_data_collection(self, parameters: dict):
        """Сбор данных для оформления заказа"""
        bouquet_info = await get_bouquet_by_title(bouquet_title=parameters.get("bouquet_title"))
        logging.info(f"bouquet_info: {json.dumps(bouquet_info, ensure_ascii=False, indent=4)}")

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
                content=[TextContent(type="text", text=f"Ошибка данных: {str(e)}")],
                isError=True
            )

        output = await order_data_collection(order_model)
        content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
        logging.info(f"Ответ order_data_collection: {json.dumps(output, ensure_ascii=False, indent=4)}")
        return CallToolResult(content=content)