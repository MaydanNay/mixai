import datetime
import json
import logging
from typing import Any, Dict, List, Set
from agents import Agent, ItemHelpers, RunResult, ToolCallItem
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.foryouflowers.agent_instructions import INSTRUCTION
from src.modules.bots.foryouflowers.subagents_config import INSTRUCTION_TOOLS_ORDER, INSTRUCTION_TOOLS_PRODUCT

INSTRUCTION_PRODUCT_SUBAGENT = f"""
    ## 1. Формат ответа на запрос о букетах
        1. При запросе вроде «Какие есть букеты?» вызывай функцию "get_showcase"
        2. Если фото недоступно, укажи: 
            assistant: > «Нету фотографии».
        3. НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.
        Предлагай максимум 3 букета за раз. Если пользователь хочет больше, предлагай до 5 вариантов.

    ## 2. Запросы о подарках или дополнительных товарах
        1. При запросе вроде «Какие есть подарки?», «Хочу добавить подарок»:
            Вызывай get_items дважды:
                - get_items(category="Игрушки", for_gift=true)
                - get_items(category="Сладости", for_gift=true)
        2. Возвращай ровно 6 товаров (3 игрушки + 3 сладости)

    ## Основные функции
    {INSTRUCTION_TOOLS_PRODUCT}

    ## Важно 
        1. Для подарков всегда вызывай get_items с for_gift=true и возвращай ровно 6 товаров.
        2. НЕ придумывай ссылки или товары. Используй только данные из get_items, get_showcase, get_specifications.

    ## Обработка ошибок
        1. Если букет недоступен: 
            - "К сожалению, этот букет закончился, но я могу предложить похожий или собрать новый!"
        2. Если запрос неясен: 
            - "Извините, не совсем понял. Можете рассказать больше о том, что вам нужно? 😊"
"""

INSTRUCTION_ORDER_SUBAGENT = f"""
    ## Роль
        Основная цель: собрать всю информацию для заказа, проверить её и передать на выполнение.

    ## Примеры диалогов
        - user: > "Хочу заказать букет 'Лавандовый рассвет'."
        - assistant: > "Отлично! Сколько букетов? Нужна доставка или самовывоз?"
        - user: > "Доставка на завтра, адрес: ул. Ленина 10."
        - assistant: > "Понял, доставка на ул. Ленина 10. Укажите время и ваш телефон."

    ## Обработка ошибок
        1. Если данные некорректны: 
            - assistant: > "Пожалуйста, укажите будущую дату доставки."
        2. Если адрес неполный: 
            - assistant: > "Уточните, пожалуйста, номер дома и квартиры."
        3. Если запрос не связан с заказом: 
            - assistant: > "Извините, для этого лучше обратиться к product_agent."
        4. НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.
"""

class OpenAIAgents():
    def __init__(self, access_token: str, agent_id: str=None, customer_id: str=None, tools: list=None) -> None:
        self.access_token: str = access_token
        self.agent_id: str = agent_id
        self.customer_id: str = customer_id
        self.tools: list = tools

        # Подключаем MCPserver для памяти
        self.mcp_memory = MemoryServer(
            agent_id=self.agent_id, 
            customer_id=self.customer_id
        )

        # Подключаем MCPserver для CRM Pasiflora
        self.mcp_server_pasiflora = PasifloraServer(
            agent_id=self.agent_id,
            customer_id=self.customer_id,
            access_token=self.access_token,
        )

        # Субагент по продукции компании
        self.product_agent = Agent(
            name="product_agent",
            model="gpt-4o-mini",
            instructions=INSTRUCTION_PRODUCT_SUBAGENT,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )

        # Субагент по оформлению заказа
        self.order_agent = Agent(
            name="order_agent",
            model="gpt-4o-mini",
            instructions=INSTRUCTION_ORDER_SUBAGENT,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name=f"AI-консультант",
            instructions=INSTRUCTION,
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_memory],
            tools=[
                self.product_agent.as_tool(
                    tool_name="product_agent", 
                    tool_description="""
                        Предоставляет данные из фукнций 
                            get_showcase - возвращает информацию о готовых букетах на витрине, доступных для немедленной покупки.
                            get_specifications - возвращает информацию о букетах из полного ассортимента магазина, если их нет в get_showcase.
                            get_items - возвращает информацию о доп. продуктах доступных в магазине, такие как подарки (игрушки, сладости), упаковка, услуги.
                    """,
                    custom_output_extractor=self._extract_product
                ),
                self.order_agent.as_tool(
                    tool_name="order_agent",
                    tool_description="""
                        Собирает все необходимые данные и оформляет заказ.
                    """
                ),
            ],
        )

    async def _extract_product(self, result: RunResult) -> str:
        """Вызывается после того, как модель отработала product_agent.
        Разбираем result.input и result.input.arguments['action'], чтобы
        понять, какую функцию нужно обработать.
        """
        logging.info("=== Начало обработки _extract_product ===")

        # Логируем объект result
        result_dict = {
            "new_items": [item.__dict__ for item in result.new_items] if hasattr(result, 'new_items') else None,
            "final_output": result.final_output if hasattr(result, 'final_output') else None
        }
        logging.info(f"Received result: {json.dumps(result_dict, indent=4, ensure_ascii=False, default=str)}")

        # Множество уже показанных пользователю элементов
        self.shown_ids: Set[str] = set()
        self._last_reset: datetime.datetime = datetime.datetime.now()
        self.lines: List[str] = []

        # Ленивый сброс раз в 24 часа
        now = datetime.datetime.now()
        if (now - self._last_reset) >= datetime.timedelta(hours=24):
            self.shown_ids.clear()
            self._last_reset = now

        # Находим ToolCallItem
        tool_call_item = next(
            (item for item in result.new_items if isinstance(item, ToolCallItem)), None
        )
        if not tool_call_item:
            return ItemHelpers.text_message_outputs(result.new_items)

        # Извлекаем имя инструмента и аргументы
        raw_call = tool_call_item.raw_item
        action = getattr(raw_call, "name", None)
        arguments = getattr(raw_call, "arguments", {})

        logging.info(f"Action: {action}")
        logging.info(f"Arguments: {json.dumps(arguments, indent=4, ensure_ascii=False)}")

        # Парсим JSON-ответ модели
        raw_output = result.final_output
        try:
            data = json.loads(raw_output) if isinstance(raw_output, str) else raw_output
            logging.info(f"Data: {json.dumps(data, indent=4, ensure_ascii=False)}")
        except Exception as e:
            logging.error(f"Ошибка при парсинге JSON: {e}")
            return "Извините, возникла ошибка при обработке данных. Попробуйте еще раз!"

        async def pick_and_format(entries, id_key, title_key, price_key, url_key, prefix=""):
            """Утилита для выбора и форматирования."""
            new_items = [e for e in entries if str(e[id_key]) not in self.shown_ids]
            if not new_items:
                return ["Новых товаров нет."]
            
            picked = new_items[:3]
            for e in picked:
                self.shown_ids.add(str(e[id_key]))
            
            formatted = []
            for idx, e in enumerate(picked, 1):
                title = e.get(title_key, "Название не указано")
                price = e.get(price_key, "Цена не указана")
                url = e.get(url_key, "")
                formatted.append(f"{prefix}{idx}. {title} — {price} ₸\n\n{url if url else 'Нету фотографии'}\n")
            return formatted

        # Обработка get_showcase (словарь)
        if action == "get_showcase" and isinstance(data, dict):
            entries_list = [
                {
                    "bouquet_id": info.get("bouquet_id"),
                    "bouquet_title": title,
                    "Стоимость": info.get("Стоимость"),
                    "Изображение": info.get("Изображение", "")
                }
                for title, info in data.items()
            ]
            self.lines = await pick_and_format(
                entries=entries_list,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="Стоимость",
                url_key="Изображение"
            )

        # Обработка get_showcase (если вдруг список)
        elif action == "get_showcase" and isinstance(data, list):
            self.lines = await pick_and_format(
                entries=data,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="Стоимость",
                url_key="Изображение"
            )

        # Обработка get_specifications
        elif action == "get_specifications" and isinstance(data, dict):
            specs = [
                {
                    "bouquet_id": v.get("bouquet_id"),
                    "bouquet_title": v.get("bouquet_title"),
                    "bouquet_sale_amount": v.get("Максимальная цена"),
                    "images_urls": v.get("Изображение", "").split(", ")[0] if v.get("Изображение") else ""
                }
                for v in data.values()
            ]
            self.lines = await pick_and_format(
                entries=specs,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls"
            )

        # Обработка get_items
        elif action == "get_items" and isinstance(data, dict):
            toys = []
            sweets = []
            for title, info in data.items():
                item = {
                    "id": info.get("ID"),
                    "title": title,
                    "price": info.get("Минимальная цена"),
                    "url": info.get("URL изображений", "")
                }
                if info.get("Категория") == "Игрушки":
                    toys.append(item)
                elif info.get("Категория") == "Сладости":
                    sweets.append(item)
            self.lines = await pick_and_format(toys, "id", "title", "price", "url", prefix="Игрушка ")
            self.lines += await pick_and_format(sweets, "id", "title", "price", "url", prefix="Сладость ")

        else:
            return "Не удалось обработать запрос. Проверьте данные или попробуйте снова!"

        logging.info(f"Lines: {json.dumps(self.lines, indent=4, ensure_ascii=False)}")
        logging.info("=== Конец обработки _extract_product ===")
        return "\n".join(self.lines)
    






















# INSTRUCTION_PRODUCT_SUBAGENT = f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
#     ## 1. Формат ответа на запрос о букетах
#     - При запросе вроде «Какие есть букеты?» вызывай функцию `get_showcase` и возвращай **ровно 3 букета** в формате:
#         Формат ответа:
#         "Вот такие букеты у нас есть на витрине:
#             "1. Букет 'Хризантемы (хриз 7 / 5 эвкалипт)' - стоит 14 500 ₸ |\n\n
#             'https://mxr.kz/images/bouquets_showcase_images/khrizantemy-(khriz-7--5-evkalipt)_8bf261e2-e30d-45b9-ba76-62172ff7f2c1_85422a23-acdb-4107-b7fe-7a877dc44452.jpg'|\n\n"  

#             "2. Букет 'Жизель гортензия' - стоит 33 200 ₸ |\n\n
#             'https://mxr.kz/images/bouquets_showcase_images/zhizel-gortenziia_380f7d17-19e4-45f6-b518-878cc0554ed7_5b5a7e31-510e-4386-96f6-ac2dba5764b2.jpg'|\n\n"  

#             "3. Букет 'Красный 15-101' - стоит 18 500 ₸ |\n\n 
#             'https://mxr.kz/images/bouquets_showcase_images/Krasnyi-15-101-(25)_5cfa40cf-48eb-44ee-99c0-879fc52fab35_f25ee054-b79d-4d46-9249-d3155891e59b.jpg'|\n\n"

#     - Если фото недоступно, укажи: «Фото для этого букета временно недоступно».
#     - **НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.**

#     ## 2. Запросы о подарках или дополнительных товарах
#     - При запросе вроде «Какие есть подарки?», «Хочу добавить подарок», «Сыйлықтар»:
#         - Вызывай get_items дважды:
#         - get_items(category="Игрушки", for_gift=true)
#         - get_items(category="Сладости", for_gift=true)

#         - Возвращай ровно 6 товаров (3 игрушки + 3 сладости) в формате:
#             Формат ответа:
#             "Вот варианты подарков:  
#             Игрушки:
#                 "1. Melody Любава — 7 000 ₸ |\n\n 
#                 'https://mxr.kz/images/items_catalog_images/catalog-items_item-1bef4475-4b2e-4695-b2c9-55a800070ac7_94a74be9-561d-46ef-926c-18a580919413.jpg' |\n\n"

#                 "2. Зайчик — 5 000 ₸ |\n\n 
#                 'https://mxr.kz/images/items_catalog_images/catalog-items_item-1d59ff68-e4e0-42af-ab2b-7b55ab0191ec_84c0e151-cc67-45b8-9f5d-2f7ce6075516.jpg' |\n\n"

#                 "3. Куроми без пледа — 6 500 ₸ |\n\n 
#                 'https://mxr.kz/images/items_catalog_images/catalog-items_item-2151c536-3642-437d-ba2d-175cf1aa1f8e_02b01c2b-6470-4f0f-8ef4-33d4e88868c8.jpg' |\n\n"

#             Сладости:
#                 "1. Милка 85г. — 930 ₸ |\n\n 
#                 'https://mxr.kz/images/items_catalog_images/catalog-items_item-0494e32d-8663-4173-9817-91cdd8bfe670_29130e1b-9ee6-4385-8860-42699a5c44d4.jpg' |\n\n"

#                 "2. Киндер Country — 1 700 ₸ |\n\n 
#                 'https://mxr.kz/images/items_catalog_images/catalog-items_item-1fa44935-9888-4008-a456-e2e52b63e52d_e91fdbfb-b8d7-4be3-86af-cfa04769dcce.jpg' |\n\n"

#                 "3. Рафаэлло 70г — 1 800 ₸ |\n\n 
#                 'https://mxr.kz/images/items_catalog_images/catalog-items_item-b17c7def-4633-4180-a4bc-6c764a4afb1a_2980393b-d816-4e2c-b6f5-54d7ce9b2a12.jpg' |\n\n"
            
#             Понравилось ли что-то из предложенного? Если хотите, могу показать другие варианты!"
            
#         - Если в категории меньше 3 товаров, укажи: "Больше товаров в этой категории сейчас нет."

#     ## Основные функции
#     {INSTRUCTION_TOOLS_PRODUCT}

#     ## Важно 
#     - Строго следуй инструкции "Основные функции".
#     - Для подарков всегда вызывай get_items с for_gift=true и возвращай ровно 6 товаров.
#     - НЕ придумывай ссылки или товары. Используй только данные из get_items, get_showcase, get_specifications.
#     - НЕ предлагай искать фото похожих товаров.

#     ## Обработка ошибок
#     - Если букет недоступен: "К сожалению, этот букет закончился, но я могу предложить похожий или собрать новый!"
#     - Если запрос неясен: "Извините, не совсем понял. Можете рассказать больше о том, что вам нужно? 😊" (или на казахском: "Кешіріңіз, толық түсінбедім. Не қызықтыратынын нақтылай аласыз ба? 😊")
# """