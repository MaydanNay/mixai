import json
import logging
import datetime
import unicodedata
from mcp import Tool
from typing import List, Optional, Set, Union
from mcp.types import TextContent
from pydantic import ValidationError
from agents.mcp.server import MCPServer, CallToolResult

from src.modules.bots.models.order_data import OrderData
from src.modules.connections.pasiflora.cache.get_cache import get_cache
from src.modules.bots.tools.order_data_collection import order_data_collection

from src.modules.connections.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.pasiflora.tools.order_data_collection import tool_order_data_collection, tool_select_bouquet

def normalize_title(text: str) -> str:
    """Убирает лишние пробелы, нормализует Unicode и приводит к casefold().
    Гарантирует единое представление любых названий.
    """
    return unicodedata.normalize("NFC", text or "").strip().casefold()

def normalize_composition(text: str) -> str:
    """Нормализует текст состава: удаляет пробелы, приводит к нижнему регистру."""
    return unicodedata.normalize("NFC", text or "").replace(" ", "").casefold()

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
        self.bouquets: dict = {}
        self.specifications: dict = {}
        self.selected_bouquet_id: str = ""
        self.selected_bouquet_type: str = ""

    def _filter_by_price(self, entries: List[dict], cost: Optional[Union[str, int, float]], price_key: str) -> List[dict]:
        """Фильтрует список элементов по цене в диапазоне"""
        # Обработка cost: удаляем пробелы и преобразуем в float
        if cost is None:
            return entries
        try:
            cost = float(str(cost).replace(" ", ""))
        except ValueError:
            logging.error("Некорректная цена для фильтрации")
            return entries

        # Определяем ценовой диапозон
        min_cost = cost * 0.8
        max_cost = cost * 1.2

        # Фильтрация с учетом возможных строковых цен в данных
        filtered = []
        for e in entries:
            try:
                item_price = float(str(e[price_key]).replace(" ", ""))
                if min_cost <= item_price <= max_cost:
                    filtered.append(e)
            except (KeyError, ValueError):
                continue
        return filtered

    # def _filter_by_composition(self, entries: List[dict], flower: Optional[str], composition_key: str) -> List[dict]:
    #     """Фильтрует список элементов по ключевому слову в составе букета"""
    #     if not flower:
    #         return entries
    #     normalized_flower = normalize_composition(flower)
    #     if not normalized_flower:
    #         return entries

    #     filtered = []
    #     for e in entries:
    #         composition = e.get(composition_key, "")
    #         if isinstance(composition, list):
    #             composition = " ".join(composition)
    #         normalized_composition = normalize_composition(composition)
    #         if normalized_flower in normalized_composition:
    #             filtered.append(e)
    #     return filtered

    def _filter_by_composition(self, entries, flower, composition_key):
        if not flower:
            return entries
        nf = normalize_composition(flower)
        filtered = []
        for e in entries:
            comps = e.get(composition_key, [])
            # убедимся, что работаем со списком
            if not isinstance(comps, list):
                comps = [comps]
            for item in comps:
                # для словарей — склеиваем все строковые поля
                if isinstance(item, dict):
                    text = " ".join(str(v) for v in item.values())
                else:
                    text = str(item)
                if nf in normalize_composition(text):
                    filtered.append(e)
                    break
        return filtered


    async def pick_and_format(self, entries, id_key, title_key, price_key, url_key, composition=None, prefix=""):  
        """Утилиты для выбора и форматирования с циклическим повтором"""
        formatted = []

        # Ленивый сброс раз в 24 часа
        now = datetime.datetime.now()
        if (now - self._last_reset) >= datetime.timedelta(hours=24):
            self.shown_ids.clear()
            self._last_reset = now

        # Фильтруем товары, исключая уже показанные
        new_items = [e for e in entries if str(e[id_key]) not in self.shown_ids]

        # Если новых нет — сбрасываем shown_ids и даём заголовок
        if not new_items:
            self.shown_ids.clear()
            formatted.append("Новых товаров нет, я прислал вам все, что было")
            
            # После сброса всё снова «новое»
            new_items = entries

        # Выбираем первые 3 из new_items
        picked = new_items[:3]
        for e in picked:
            self.shown_ids.add(str(e[id_key]))

        # Форматируем каждый выбранный товар
        for idx, e in enumerate(picked, 1):
            comp_text = ""
            if composition and e.get(composition):
                comp_text = f"Состав:\n{e[composition]}\n\n"
                # comp_text = f"Состав:\n{json.dumps(e[composition], ensure_ascii=False, indent=2)}\n\n"

            formatted.append(
                f"{prefix}{idx}. {e[title_key]} - {e[price_key]} ₸\n\n"
                f"{comp_text}"
                f"{(e[url_key][0] if isinstance(e[url_key], list) else e[url_key])}\n"
                f"bouquet_id: {e[id_key]}\n")
        logging.info(f"[pick_and_format] formatted {formatted}")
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
    

    async def _ensure_showcase_loaded(self):
        """Ленивая загрузка витрины с приведением ключей к нижнему регистру."""
        if not self.bouquets:
            data = await get_cache.get_showcase()

            if isinstance(data, dict):
                self.bouquets = {
                    normalize_title(k): v
                    for k, v in data.items()
                }
                logging.info(f"\n\n[_ensure_showcase_loaded] self.bouquets {self.bouquets}\n\n")
            else:
                logging.error("[_ensure_showcase_loaded] Неверный формат витрины")
                self.bouquets = {}

    async def _ensure_specs_loaded(self):
        """Ленивая загрузка спецификаций с приведением названий к нижнему регистру."""
        if not self.specifications:
            data = await get_cache.get_specifications()
            logging.info(f"\n\n[_ensure_specs_loaded] data {data}\n\n")

            if isinstance(data, dict):
                self.specifications = {
                    k: {
                        **v,
                        "_title_norm": normalize_title(v.get("bouquet_title", ""))
                    }
                    for k, v in data.items() if isinstance(v, dict)
                }
            else:
                logging.error("[_ensure_specs_loaded] Неверный формат спецификаций")
                self.specifications = {}

    async def select_bouquet(self, parameters: dict):
        title_in = parameters.get("bouquet_title", "")
        title_norm = normalize_title(title_in)

        # Сначала витрина
        await self._ensure_showcase_loaded()
        bouquet = self.bouquets.get(title_norm)
        if bouquet:
            self.selected_bouquet_id = bouquet.get("bouquet_id", "")
            self.selected_bouquet_type = bouquet.get("bouquet_type", "")
            return CallToolResult(
                content=[TextContent(type="text",
                    text=f"Букет '{title_in}' выбран. ID: {self.selected_bouquet_id}, Тип: {self.selected_bouquet_type}"
                )]
            )

        # Затем спецификации
        await self._ensure_specs_loaded()
        for spec in self.specifications.values():
            spec_norm = spec.get("_title_norm", normalize_title(spec.get("bouquet_title", "")))
            if spec_norm == title_norm:
                self.selected_bouquet_id = spec.get("bouquet_id", "")
                self.selected_bouquet_type = spec.get("bouquet_type", "")
                return CallToolResult(
                    content=[TextContent(type="text",
                        text=f"Букет '{title_in}' (из спецификаций) выбран. ID: {self.selected_bouquet_id}, Тип: {self.selected_bouquet_type}"
                    )]
                )
            
        # Если не нашли
        logging.info(f"Букет '{title_in}' не найден ни в витрине, ни в спецификациях.")
        return CallToolResult(
            content=[TextContent(type="text", text=f"Букет с названием '{title_in}' не найден.")],
            isError=True)


    async def _get_showcase(self, parameters: dict):
        cost = parameters.get("price")
        flower = parameters.get("flower")

        try:
            output = await get_cache.get_showcase()
            logging.info(f"Тип output: {type(output)}")
            # logging.info(f"Получено {json.dumps(output, indent=4, ensure_ascii=False)} из get_showcase")

            # Проверка, что output - словарь
            if isinstance(output, dict):
                for key, value in output.items():
                    if isinstance(value, str):
                        try:
                            output[key] = json.loads(value)
                        except json.JSONDecodeError:
                            logging.error(f"Не удалось распарсить данные для {key}: {value}")
                self.bouquets = output
            else:
                raise TypeError(f"Неподдерживаемый тип данных: {type(output)}")

            # Формирование списка записей
            entries = []
            for title, v in output.items():
                if isinstance(v, dict):
                    record = v.copy()
                    record["bouquet_title"] = title
                    entries.append(record)
                else:
                    logging.error(f"Некорректные данные для {title}: {v}")

            logging.info(f"Тип первого элемента: {type(entries[0]) if entries else 'пустой список'}")
            logging.info(f"Получено {len(entries)} записей из get_showcase")

            # Фильтрация по цене
            filtered_entries = self._filter_by_price(entries, cost, "Стоимость")

            # Фильтрация по составу
            filtered_entries = self._filter_by_composition(filtered_entries, flower, "Состав букета")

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

    
    # async def _get_specifications(self, parameters: dict):
    #     cost = parameters.get("price")
    #     flower = parameters.get("flower")

    #     try:
    #         output = await get_cache.get_specifications()
    #         logging.info(f"Тип output: {type(output)}")
    #         logging.info(f"Получено {json.dumps(output, indent=4, ensure_ascii=False)} из get_specifications")

    #         # Сохраняем данные букетов в атрибут класса
    #         if isinstance(output, dict):
    #             for key, value in output.items():
    #                 if isinstance(value, str):
    #                     try:
    #                         output[key] = json.loads(value)
    #                     except json.JSONDecodeError:
    #                         logging.error(f"Не удалось распарсить данные для {key}: {value}")
    #             self.specifications = output
    #         else:
    #             raise TypeError(f"Неподдерживаемый тип данных: {type(output)}")
            
    #         # Формирование списка спецификаций
    #         specs = []
    #         for title, v in output.items():
    #             if isinstance(v, dict):
    #                 spec = {
    #                     "bouquet_id": v.get("bouquet_id"),
    #                     "bouquet_title": v.get("bouquet_title"),
    #                     "bouquet_sale_amount": v.get("Максимальная цена"),
    #                     "images_urls": v.get("Изображение", "").split(", ")[0],
    #                     "composition": v.get("Варианты букета", [])
    #                 }
    #                 specs.append(spec)
    #             else:
    #                 logging.error(f"Некорректные данные для {title}: {v}")

    #         # Фильтрация по цене
    #         filtered_specs = self._filter_by_price(specs, cost, "bouquet_sale_amount")

    #         logging.info(f"Тип composition для {spec['bouquet_title']}: {type(spec['composition'])}")
    #         logging.info(f"Composition для букета {spec['bouquet_title']}: {spec['composition']!r}")

    #         # Фильтрация по составу
    #         filtered_specs = self._filter_by_composition(filtered_specs, flower, "composition")
            
    #         self.lines = await self.pick_and_format(
    #             entries=filtered_specs,
    #             id_key="bouquet_id",
    #             title_key="bouquet_title",
    #             price_key="bouquet_sale_amount",
    #             url_key="images_urls",
    #             composition="composition")
    #         content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
    #         return CallToolResult(content=content)
    #     except Exception as e:
    #         logging.error(f"Ошибка при получении get_specifications: {e}")
    #         return CallToolResult(
    #             content=[TextContent(type="text", text="Ошибка при получении данных get_specifications.")],
    #             isError=True)


    async def _get_specifications(self, parameters: dict):
        cost = parameters.get("price")
        flower = parameters.get("flower")

        try:
            # Получаем сырой кеш
            output = await get_cache.get_specifications()
            logging.info(f"Получено {json.dumps(output, indent=4, ensure_ascii=False)} из get_specifications")

            # Если в кеше строки лежат как JSON-закодированные, распарсим
            if isinstance(output, dict):
                for k, v in output.items():
                    if isinstance(v, str):
                        try:
                            output[k] = json.loads(v)
                        except json.JSONDecodeError:
                            logging.error(f"Не удалось распарсить данные для {k}: {v}")
                self.specifications = output
            else:
                raise TypeError(f"Неподдерживаемый тип данных: {type(output)}")

            # Шаг 1: Соберём “сырые” записи, где у каждого букета — список вариантов
            raw = []
            for title, v in output.items():
                if not isinstance(v, dict):
                    logging.error(f"Некорректные данные для {title}: {v}")
                    continue

                raw.append({
                    "bouquet_id":        v.get("bouquet_id"),
                    "bouquet_title":     v.get("bouquet_title"),
                    "max_price":         v.get("Максимальная цена"),
                    "image_url":         v.get("Изображение", "").split(", ")[0],
                    "variants":          v.get("Варианты букета", []),
                })

            # Шаг 2: “Разворачиваем” каждый вариант в отдельный словарь
            specs = []
            for item in raw:
                for var in item["variants"]:
                    # Собираем итоговый заголовок: основное название + название варианта
                    base = item["bouquet_title"] or ""
                    vt   = var.get("Название варианта букета") or ""
                    full_title = f"{base} {vt}".strip()

                    specs.append({
                        "bouquet_id":           item["bouquet_id"],
                        "bouquet_title":        full_title,
                        # Стоимость в формате строки, но фильтрация умеет сравнивать
                        "bouquet_sale_amount":  var.get("Стоимость варианта букета"),
                        "images_urls":          item["image_url"],
                        # теперь это просто строка, фильтр по составу и форматтер к этому готовы
                        "composition":          var.get("Состав букета"),
                    })

            # Шаг 3: фильтрация по цене
            filtered = self._filter_by_price(specs, cost, "bouquet_sale_amount")

            # Шаг 4: фильтрация по составу (ищем flower в строке composition)
            filtered = self._filter_by_composition(filtered, flower, "composition")

            # Шаг 5: собираем в итоговый вывод
            self.lines = await self.pick_and_format(
                entries=filtered,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls",
                composition="composition"
            )

            content = [TextContent(type="text", text=json.dumps(self.lines, ensure_ascii=False))]
            return CallToolResult(content=content)

        except Exception as e:
            logging.error(f"Ошибка при получении get_specifications: {e}")
            return CallToolResult(
                content=[TextContent(type="text", text="Ошибка при получении данных get_specifications.")],
                isError=True
            )

        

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

            # Фильтрация по цене
            filtered_toys = self._filter_by_price(toys, cost, "price")
            filtered_sweets = self._filter_by_price(sweets, cost, "price")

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
        bouquet_id = parameters.get("bouquet_id")
        bouquet_type = parameters.get("bouquet_type")
        bouquet_title = parameters.get("bouquet_title")
        logging.info(f"\n\n\n=== [Результат агента]\nbouquet_title {bouquet_title}\nbouquet_id{bouquet_id}\nbouquet_type {bouquet_type} ===\n\n\n")

        # Если букет не выбран, пытаемся его выбрать по названию
        if not self.selected_bouquet_id or not self.selected_bouquet_type:
            if bouquet_title:
                logging.info(f"\n\n[_order_data_collection] запускаем select_bouquet\n\n")
                select_result = await self.select_bouquet({"bouquet_title": bouquet_title})
                if select_result.isError:
                    logging.error(f"\n\n[_order_data_collection] ошибка select_result {select_result}\n\n")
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
            "bouquet_type": bouquet_type,
            "bouquet_quantity": parameters.get("bouquet_quantity"),
            "bouquet_price": parameters.get("bouquet_price"),
            "variant_bouquet_title": parameters.get("variant_bouquet_title") or "",
            "variant_bouquet_data": parameters.get("variant_bouquet_data") or "",
            "additional_product_name": parameters.get("additional_product_name") or "",
            "additional_product_quantity": parameters.get("additional_product_quantity") or 0,
            "additional_product_price": parameters.get("additional_product_price") or 0.0,
            "description_order": parameters.get("description_order") or "",
            "delivery": parameters.get("delivery") or False,
            "delivery_address": parameters.get("delivery_address") or "",
            "delivery_street": parameters.get("delivery_street") or "",
            "delivery_house": parameters.get("delivery_house") or "",
            "delivery_building": parameters.get("delivery_building") or "",
            "delivery_apartment": parameters.get("delivery_apartment") or "",
            "delivery_comments": parameters.get("delivery_comments") or "",
            "delivery_contact": parameters.get("delivery_contact") or "",
            "delivery_phone": parameters.get("delivery_phone") or "",
            "delivery_datetime": parameters.get("delivery_datetime"),
            "total_cost": parameters.get("total_cost"),
            "customer_name": parameters.get("customer_name"),
            "customer_phone": parameters.get("customer_phone"),
            "customer_gender": parameters.get("customer_gender") or "",
            "customer_instagram": parameters.get("customer_instagram") or "",
        }
        logging.info(f"[_order_data_collection] сформированный params {json.dumps(params, indent=4, ensure_ascii=False)}")
        
        try:
            order_model = OrderData(**params)
        except ValidationError as e:
            logging.error(f"[_order_data_collection] order_model {e}")
            return CallToolResult(
                content=[TextContent(type="text", text=f"Ошибка данных: {e}", ensure_ascii=False)],
                isError=True)
        output = await order_data_collection(order_model)
        logging.info(f"Ответ от функции order_data_collection: {json.dumps(output, ensure_ascii=False, indent=4)}")

        content = [TextContent(type="text", text=json.dumps(output, ensure_ascii=False))]
        return CallToolResult(content=content)