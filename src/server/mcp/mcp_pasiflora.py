import json
import logging
import datetime
from mcp import Tool
from typing import List, Set
from mcp.types import TextContent
from pydantic import ValidationError
from agents.mcp.server import MCPServer, CallToolResult

from src.modules.bots.models.order_data import OrderData
from src.modules.bots.tools.search_bouquet import get_bouquet_by_title
from src.modules.connections.pasiflora.cache.get_cache import get_cache
from src.modules.bots.tools.order_data_collection import order_data_collection

from src.modules.connections.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.pasiflora.tools.order_data_collection import tool_order_data_collection, tool_select_bouquet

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
            tool_order_data_collection +
            tool_select_bouquet)

        # Словарь для сопоставления имен инструментов и функций
        self._tool_functions = {
            "get_showcase": self._get_showcase,
            "get_specifications": self._get_specifications,
            "get_items": self._get_items,
            "order_data_collection": self._order_data_collection,
            "select_bouquet": self.select_bouquet,
        }

        # Множество уже показанных пользователю элементов
        self.shown_ids: Set[str] = set()
        self._last_reset: datetime.datetime = datetime.datetime.now()
        self.lines: List[str] = []

        # Атрибуты для сохранения данных букетов и спецификаций
        self.bouquets = None
        self.specifications = None
        self.selected_bouquet_id = None
        self.selected_bouquet_type = None

    async def pick_and_format(self, entries, id_key, title_key, price_key, url_key, composition=None, prefix=""):
        """Утилиты для выбора и форматирования"""
        # Ленивый сброс раз в 24 часа
        now = datetime.datetime.now()
        if (now - self._last_reset) >= datetime.timedelta(hours=24):
            self.shown_ids.clear()
            self._last_reset = now

        # Фильтруем товары, исключая те, что уже были показаны
        new_items = [e for e in entries if str(e[id_key]) not in self.shown_ids]
        if not new_items:
            return ["Новых товаров нет, я прислал вам все, что было"]
        
        # Выбираем первые 3 новых товара
        picked = new_items[:3]
        
        # Сохраняем ID только тех товаров, которые показываем
        for e in picked:
            self.shown_ids.add(str(e[id_key]))
        
        # Форматируем информацию о товарах для вывода
        formatted = []
        for idx, e in enumerate(picked, 1):
            # Собираем текст состава, если надо
            comp_text = ""
            if composition and composition in e and e.get(composition):
                comp_text = (
                    f"\n\nСостав:\n"
                    f"{e[composition]}\n")

            # Формируем один вывод на элемент
            formatted.append(
                f"{prefix}{idx}. {e[title_key]} — {e[price_key]} ₸"
                f"{comp_text}\n"
                f"{(e[url_key][0] if isinstance(e[url_key], list) else e[url_key])}"
                f"ID: {id_key}")
        logging.info(formatted)
        return formatted
        
    @property
    def name(self) -> str:
        return self._name

    async def connect(self):
        """Подключение к серверу"""
        pass

    async def cleanup(self):
        """Очистка ресурсов сервера"""
        pass

    async def list_tools(self):
        """Список функций"""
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
        """Выполняет вызов инструмента"""
        self._current_tool = tool_name
        logging.info(f"Вызов инструмента: {tool_name} с параметрами: {json.dumps(parameters, ensure_ascii=False, indent=4)}")
        
        tool_function = self._tool_functions.get(tool_name)
        if tool_function:
            return await tool_function(parameters)
        else:
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps(f"Неизвестный инструмент: {tool_name}"), ensure_ascii=False)],
                isError=True)
    
    async def _ensure_data_loaded(self):
        """Проверяет и загружает данные букетов и спецификаций, если они отсутствуют."""
        if not hasattr(self, 'bouquets') or not self.bouquets:
            try:
                await self._get_showcase({})
            except Exception as e:
                logging.error(f"Не удалось загрузить bouquets: {e}")
        if not hasattr(self, 'specifications') or not self.specifications:
            try:
                await self._get_specifications({})
            except Exception as e:
                logging.error(f"Не удалось загрузить specifications: {e}")

    # async def select_bouquet(self, parameters: dict):
    #     await self._ensure_data_loaded()
    #     bouquet_title = parameters.get("bouquet_title")
    #     if not bouquet_title:
    #         return CallToolResult(
    #             content=[TextContent(type="text", text="Не указано название букета.")],
    #             isError=True)
        
    #     # Проверка в bouquets
    #     if self.bouquets:
    #         bouquet = self.bouquets.get(bouquet_title)
    #         if bouquet:
    #             logging.info(f"Тип bouquet: {type(bouquet)}")
    #             if isinstance(bouquet, dict):
    #                 self.selected_bouquet_id = bouquet.get('bouquet_id')
    #                 return CallToolResult(
    #                     content=[TextContent(type="text", text=f"Букет '{bouquet_title}' выбран. ID: {self.selected_bouquet_id}")])
    #             else:
    #                 logging.error(f"Данные о букете не являются словарем: {bouquet}")

    #     # Проверка в specifications
    #     if self.specifications:
    #         for bouquet in self.specifications.values():
    #             if bouquet.get("bouquet_title") == bouquet_title:
    #                 self.selected_bouquet_id = bouquet.get('bouquet_id')
    #                 return CallToolResult(
    #                     content=[TextContent(type="text", text=f"Букет '{bouquet_title}' выбран. ID: {self.selected_bouquet_id}")])
        
    #     logging.info(f"Букет '{bouquet_title}' не найден.")
    #     return CallToolResult(
    #         content=[TextContent(type="text", text=f"Букет с названием '{bouquet_title}' не найден.")],
    #         isError=True)

    async def select_bouquet(self, parameters: dict):
        await self._ensure_data_loaded()
        bouquet_title = parameters.get("bouquet_title")
        if not bouquet_title:
            return CallToolResult(
                content=[TextContent(type="text", text="Не указано название букета.")],
                isError=True)
        
        # Проверка в bouquets
        if self.bouquets:
            bouquet = self.bouquets.get(bouquet_title)
            if bouquet:
                logging.info(f"Тип bouquet: {type(bouquet)}")
                if isinstance(bouquet, dict):
                    self.selected_bouquet_id = bouquet.get('bouquet_id')
                    self.selected_bouquet_type = bouquet.get('bouquet_type')  # Извлекаем тип букета
                    return CallToolResult(
                        content=[TextContent(type="text", text=f"Букет '{bouquet_title}' выбран. ID: {self.selected_bouquet_id}, Тип: {self.selected_bouquet_type}")])
                else:
                    logging.error(f"Данные о букете не являются словарем: {bouquet}")

        # Проверка в specifications
        if self.specifications:
            for bouquet in self.specifications.values():
                if bouquet.get("bouquet_title") == bouquet_title:
                    self.selected_bouquet_id = bouquet.get('bouquet_id')
                    self.selected_bouquet_type = bouquet.get('bouquet_type')  # Извлекаем тип букета
                    return CallToolResult(
                        content=[TextContent(type="text", text=f"Букет '{bouquet_title}' выбран. ID: {self.selected_bouquet_id}, Тип: {self.selected_bouquet_type}")])
        
        logging.info(f"Букет '{bouquet_title}' не найден.")
        return CallToolResult(
            content=[TextContent(type="text", text=f"Букет с названием '{bouquet_title}' не найден.")],
            isError=True)

    async def _get_showcase(self, parameters: dict):
        cost = parameters.get("price")
        logging.info(f"cost: {cost}")
        try:
            output = await get_cache.get_showcase()
            logging.info(f"Тип output: {type(output)}")
            # logging.info(f"Получено {json.dumps(output, indent=4, ensure_ascii=False)} из get_showcase")

            # Сохраняем данные букетов в атрибут класса
            if isinstance(output, dict):
                for key, value in output.items():
                    if isinstance(value, str):
                        try:
                            output[key] = json.loads(value)
                        except json.JSONDecodeError:
                            logging.error(f"Не удалось распарсить данные для {key}: {value}")
                self.bouquets = output

            # Подготовка списка записей
            if isinstance(output, dict):
                entries = []
                for title, v in output.items():
                    record = v.copy()
                    record["bouquet_title"] = title
                    entries.append(record)
                logging.info("Преобразовано dict в список записей с добавленным bouquet_title.")
            elif isinstance(output, list):
                entries = output
            else:
                raise TypeError(f"Неподдерживаемый тип данных: {type(output)}")

            logging.info(f"Тип первого элемента: {type(entries[0]) if entries else 'пустой список'}")
            logging.info(f"Получено {len(entries)} записей из get_showcase")

            # Обработка cost: удаляем пробелы и преобразуем в float
            if cost is not None:
                if isinstance(cost, str):
                    cost = float(cost.replace(" ", ""))
                elif isinstance(cost, (int, float)):
                    cost = float(cost)
                else:
                    raise ValueError("Некорректный тип для 'price'")

                min_cost = cost * 0.8
                max_cost = cost * 1.2

                # Фильтрация с учетом возможных строковых цен в данных
                filtered_entries = [
                    e for e in entries
                    if min_cost <= float(str(e["Стоимость"]).replace(" ", "")) <= max_cost]
                logging.info(f"Фильтрация по цене: диапазон {min_cost} - {max_cost}, найдено {len(filtered_entries)} товаров")
            else:
                filtered_entries = entries

            # Указываем ключи в соответствии с полями кэша
            self.lines = await self.pick_and_format(
                entries=filtered_entries,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="Стоимость",
                url_key="Изображение",
                composition="Состав букета")
            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
            return CallToolResult(content=content)
        except Exception as e:
                logging.error(f"Ошибка при получении get_showcase: {e}")
                return CallToolResult(
                    content=[TextContent(type="text", text="Ошибка при получении данных get_showcase.")],
                    isError=True)

    async def _get_specifications(self, parameters: dict):
        cost = parameters.get("price")
        try:
            output = await get_cache.get_specifications()
            logging.info(f"Тип output: {type(output)}")
            # logging.info(f"Получено {json.dumps(output, indent=4, ensure_ascii=False)} из get_specifications")

            # Сохраняем данные букетов в атрибут класса
            if isinstance(output, dict):
                for key, value in output.items():
                    if isinstance(value, str):
                        try:
                            output[key] = json.loads(value)
                        except json.JSONDecodeError:
                            logging.error(f"Не удалось распарсить данные для {key}: {value}")
                self.specifications = output

            # Формируем список спецификаций
            if isinstance(output, dict):
                logging.info(f"Получено {len(output)} спецификаций из get_specifications")
                specs = []
                for title, v in output.items():
                    spec = {
                        "bouquet_id": v.get("bouquet_id"),
                        "bouquet_title": v.get("bouquet_title"),
                        "bouquet_sale_amount": v.get("Максимальная цена"),
                        "images_urls": v.get("Изображение").split(", ")[0] if v.get("Изображение") else "",
                        "composition": v.get("Варианты букета", [])
                    }
                    specs.append(spec)
            else:
                raise TypeError(f"Неподдерживаемый тип данных: {type(output)}")

            # Обработка cost: удаляем пробелы и преобразуем в float
            if cost is not None:
                if isinstance(cost, str):
                    cost = float(cost.replace(" ", ""))
                elif isinstance(cost, (int, float)):
                    cost = float(cost)
                else:
                    raise ValueError("Некорректный тип для 'price'")

                min_cost = cost * 0.8
                max_cost = cost * 1.2

                # Фильтрация с учетом возможных строковых цен в данных
                filtered_specs = [
                    s for s in specs
                    if min_cost <= float(str(s["bouquet_sale_amount"]).replace(" ", "")) <= max_cost]
                logging.info(f"Фильтрация по цене: диапазон {min_cost} - {max_cost}, найдено {len(filtered_specs)} товаров")
            else:
                filtered_specs = specs

            self.lines = await self.pick_and_format(
                entries=filtered_specs,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls",
                composition="composition")
            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
            return CallToolResult(content=content)
        except Exception as e:
            logging.error(f"Ошибка при получении get_specifications: {e}")
            return CallToolResult(
                content=[TextContent(type="text", text="Ошибка при получении данных get_specifications.")],
                isError=True)
        
    async def _get_items(self, parameters: dict):
        category = parameters.get("category")
        cost = parameters.get("price")
        if not category:
            return CallToolResult(error="Отсутствует обязательный параметр 'category'")
        try:
            output = await get_cache.get_items(category=category)
            logging.info(f"Тип output: {type(output)}")
            if isinstance(output, list):
                logging.info(f"Тип первого элемента: {type(output[0]) if output else 'пустой список'}")
            logging.info(f"Получено {len(output)} из get_items")

            toys = []
            sweets = []
            for title, info in output.items():
                item = {
                    "id": info.get("ID"),
                    "title": title,
                    "price": info.get("Максимальная цена"),
                    "url": info.get("URL изображений"),
                }
                if info.get("Категория") == "Игрушки":
                    toys.append(item)
                elif info.get("Категория") == "Сладости":
                    sweets.append(item)

            # Обработка cost: удаляем пробелы и преобразуем в float
            if cost is not None:
                if isinstance(cost, str):
                    cost = float(cost.replace(" ", ""))
                elif isinstance(cost, (int, float)):
                    cost = float(cost)
                else:
                    raise ValueError("Некорректный тип для 'price'")

                min_cost = cost * 0.8
                max_cost = cost * 1.2

                # Фильтрация с учетом возможных строковых цен в данных
                filtered_toys = [
                    t for t in toys
                    if min_cost <= float(str(t["price"]).replace(" ", "")) <= max_cost]
                filtered_sweets = [
                    s for s in sweets
                    if min_cost <= float(str(s["price"]).replace(" ", "")) <= max_cost]
                logging.info(f"Фильтрация по цене: диапазон {min_cost} - {max_cost}, найдено {len(filtered_toys)} игрушек и {len(filtered_sweets)} сладостей")
            else:
                filtered_toys = toys
                filtered_sweets = sweets

            # Передаем отфильтрованные данные в pick_and_format
            self.lines = await self.pick_and_format(filtered_toys, "id", "title", "price", "url", prefix="Игрушка ")
            self.lines += await self.pick_and_format(filtered_sweets, "id", "title", "price", "url", prefix="Сладость ")
            
            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
            return CallToolResult(content=content)
        except Exception as e:
            logging.error(f"Ошибка при получении get_items: {e}")
            return CallToolResult(
                content=[TextContent(type="text", text="Ошибка при получении данных get_items.")],
                isError=True)
        
    async def _order_data_collection(self, parameters: dict):
        bouquet_title = parameters.get("bouquet_title")

        # Если букет не выбран, пытаемся его выбрать по названию
        if not self.selected_bouquet_id or not self.selected_bouquet_type:
            if bouquet_title:
                select_result = await self.select_bouquet({"bouquet_title": bouquet_title})
                if select_result.isError:
                    return select_result
            else:
                return CallToolResult(
                    content=[TextContent(type="text", text="Не указано название букета для выбора.")],
                    isError=True)

        # Используем выбранный букет
        bouquet_id = self.selected_bouquet_id
        bouquet_type = self.selected_bouquet_type

        if not bouquet_id or not bouquet_type:
            return CallToolResult(
                content=[TextContent(type="text", text="Не указан bouquet_id или bouquet_type.")],
                isError=True)

        params = {
            "agent_id": self.agent_id,
            "bouquet_id": bouquet_id,
            "bouquet_title": bouquet_title,
            "bouquet_type": bouquet_type,  # Используем извлеченный тип букета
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
                isError=True)
        output = await order_data_collection(order_model)
        logging.info(f"Ответ от функции order_data_collection: {json.dumps(output, ensure_ascii=False, indent=4)}")

        content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
        return CallToolResult(content=content)


    # async def _order_data_collection(self, parameters: dict):
    #     bouquet_id = None
    #     bouquet_title = parameters.get("bouquet_title")

    #     # # Если bouquet_id не передан, используем выбранный букет
    #     # if not bouquet_id and hasattr(self, 'selected_bouquet_id'):
    #     #     bouquet_id = self.selected_bouquet_id

    #     bouquet_id = self.selected_bouquet_id

    #     if not bouquet_id:
    #         return CallToolResult(
    #             content=[TextContent(type="text", text="Не указан bouquet_id и не выбран букет.")],
    #             isError=True)

    #     bouquet_type = self.selected_bouquet_id

    #     params = {
    #         "agent_id": self.agent_id,
    #         "bouquet_id": bouquet_id,
    #         "bouquet_title": bouquet_title,
    #         "bouquet_type": bouquet_type,
    #         "bouquet_quantity": parameters.get("bouquet_quantity"),
    #         "bouquet_price": parameters.get("bouquet_price"),
    #         "variant_bouquet_title": parameters.get("variant_bouquet_title"),
    #         "variant_bouquet_data": parameters.get("variant_bouquet_data"),
    #         "additional_product_name": parameters.get("additional_product_name", ""),
    #         "additional_product_quantity": parameters.get("additional_product_quantity", 0),
    #         "additional_product_price": parameters.get("additional_product_price", 0.0),
    #         "description_order": parameters.get("description_order", ""),
    #         "delivery": parameters.get("delivery", False),
    #         "delivery_address": parameters.get("delivery_address", ""),
    #         "delivery_street": parameters.get("delivery_street", ""),
    #         "delivery_house": parameters.get("delivery_house", ""),
    #         "delivery_building": parameters.get("delivery_building", ""),
    #         "delivery_apartment": parameters.get("delivery_apartment", ""),
    #         "delivery_comments": parameters.get("delivery_comments", ""),
    #         "delivery_contact": parameters.get("delivery_contact", ""),
    #         "delivery_phone": parameters.get("delivery_phone", ""),
    #         "delivery_datetime": parameters.get("delivery_datetime", ""),
    #         "total_cost": parameters.get("total_cost"),
    #         "customer_name": parameters.get("customer_name", ""),
    #         "customer_phone": parameters.get("customer_phone", ""),
    #         "customer_gender": parameters.get("customer_gender", ""),
    #         "customer_instagram": parameters.get("customer_instagram", ""),
    #     }
    #     try:
    #         order_model = OrderData(**params)
    #     except ValidationError as e:
    #         return CallToolResult(
    #             content=[TextContent(type="text", text=f"Ошибка данных: {e}", ensure_ascii=False)],
    #             isError=True)
    #     output = await order_data_collection(order_model)
    #     logging.info(f"Ответ от функции order_data_collection: {json.dumps(output, ensure_ascii=False, indent=4)}")

    #     content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
    #     return CallToolResult(content=content)