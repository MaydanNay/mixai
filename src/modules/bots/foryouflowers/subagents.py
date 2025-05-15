import json
import logging
import datetime
from typing import List, Set
from agents import Agent, ItemHelpers, RunResult, ToolCallItem

from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.foryouflowers.agent_instructions import INSTRUCTION
from src.modules.bots.foryouflowers.subagents_config import INSTRUCTION_TOOLS_ORDER, INSTRUCTION_TOOLS_PRODUCT

INSTRUCTION_PRODUCT_SUBAGENT = f"""
    ## 1. Формат ответа на запрос о букетах
        1. При запросе вроде user: > "Какие есть букеты?" предлагай букеты из результата вызыва функции "get_showcase"
        2. При запросе собрать новый или какой-то определенный букет предлагай букеты из результата вызыва функции "get_specifications"

        3. Если изображение отсутствует, укажи, что нету изображения: 
            assistant: > "Нету фотографии"

        4. НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.
        5. Не придумывай товары, которых нет в ассортименте. Если букет или товар не найден, сообщи об этом пользователю.
        6. Предлагай максимум 3 товара за раз. Если пользователь хочет больше, предлагай до 5 вариантов.

    
    ## 2. Обязательное уточнение бюджета и отбор по цене
        1. Уточнение бюджета
            * Если в запросе явно указана цена («за X», «на X») или граница («до X»), агент обрабатывает сразу.
            * Если бюджет не указан, агент обязательно уточняет:
                assistant: > "Какой у вас бюджет? В пределах какой суммы?"

        2. Интерпретация бюджета
            * «за X» или «на X» → стоимость ≤ X и ≥ минимальной цене.
            * «до X» → стоимость ≤ X.

        3. рименение при выборе
            * После уточнения бюджета → снова вызвать get_showcase или get_specifications, передав соответствующий параметр цены, и отобрать товары в рамках бюджета.
            * Предлагать товары строго по ценовым ограничениям, не выходя за рамки X.
        
        **Примеры:**
            user: «Какие есть букеты за 30 000 тг?»  
            assistant: → отобрать букеты со стоимостью ≤ 30000 ₸ и предложить их.

            user: «Что есть до 15 000 тенге?»  
            assistant: → отобрать букеты со стоимостью ≤ 15000 ₸ и предложить их.

            user: «Покажи букеты из роз»  
            assistant: → уточнить бюджет, затем отобрать из «роз» в рамках суммы.

    ## Основные функции
        {INSTRUCTION_TOOLS_PRODUCT}

    ## Важно 
        1. Для подарков всегда вызывай get_items с for_gift=true и возвращай ровно 6 товаров.
        2. НЕ придумывай ссылки или товары. Используй только данные из get_showcase, get_specifications, get_items
"""

INSTRUCTION_ORDER_SUBAGENT = f"""
    ## Роль
        Основная цель: собрать всю информацию для заказа, проверить её и передать на выполнение.

    ## Основные функции
        {INSTRUCTION_TOOLS_ORDER}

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
            access_token=self.access_token
        )

        # Субагент по продукции компании
        self.product_agent = Agent(
            name="product_agent",
            model="gpt-4o-mini",
            instructions=INSTRUCTION_PRODUCT_SUBAGENT,
            mcp_servers=[self.mcp_server_pasiflora]
        )

        # Субагент по оформлению заказа
        self.order_agent = Agent(
            name="order_agent",
            model="gpt-4o-mini",
            instructions=INSTRUCTION_ORDER_SUBAGENT,
            mcp_servers=[self.mcp_server_pasiflora]
        )

        # # Главный агент - AI-консультант
        # self.AIconsultant = Agent(
        #     name=f"AI-консультант",
        #     instructions=INSTRUCTION,
        #     model="gpt-4o-mini",
        #     mcp_servers=[self.mcp_memory],
        #     tools=[
        #         self.product_agent.as_tool(
        #             tool_name="product_agent", 
        #             tool_description="""
        #                 Предоставляет данные из фукнций 
        #                     1. Возвращает информацию о готовых букетах на витрине, которые сразу доступны для покупки.
        #                     2. Возвращает список букетах под из полного ассортимента магазина.
        #                     3. Возвращает информацию о доп. продуктах доступных в магазине, такие как подарки (игрушки, сладости), упаковка, услуги.
        #             """,
        #         ),
        #         self.order_agent.as_tool(
        #             tool_name="order_agent",
        #             tool_description="""
        #                 Собирает все необходимые данные и оформляет заказ.
        #             """
        #         ),
        #     ],
        # )

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name=f"AI-консультант",
            instructions=INSTRUCTION + INSTRUCTION_PRODUCT_SUBAGENT,
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
            tools=[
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

        logging.info(f"tool_call_item: {tool_call_item}")

        # Извлекаем имя инструмента и аргументы
        raw_call = tool_call_item.raw_item
        logging.info(f"raw_call: {raw_call}")

        action = getattr(raw_call, "name", None)
        arguments = getattr(raw_call, "arguments", {})

        logging.info(f"action: {action}")

        # Парсим JSON-ответ модели
        raw_output = result.final_output
        try:
            data = json.loads(raw_output) if isinstance(raw_output, str) else raw_output
        except Exception:
            return ItemHelpers.text_message_outputs(result.new_items)

        async def pick_and_format(entries, id_key, title_key, price_key, url_key, prefix=""):
            """Утилиты для выбора и форматирования
            """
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
                formatted.append(f"""
                    {prefix}{idx}. {e[title_key]} - {e[price_key]} ₸\n\n
                    {(e[url_key][0] if isinstance(e[url_key], list) else e[url_key])}\n
                """)
            return formatted

        if action == "get_showcase" and isinstance(data, list):
            logging.info("\n\n=== Активированна обработка get_showcase ===\n\n")
            self.lines = await pick_and_format(
                entries=data,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls"
            )

        elif action == "get_specifications" and isinstance(data, dict):
            logging.info("")
            specs = [
                {
                    "bouquet_id": v.get("bouquet_id"),
                    "bouquet_title": v.get("bouquet_title"),
                    "bouquet_sale_amount": v.get("Максимальная цена"),
                    "images_urls": v.get("Изображение").split(", ")[0] if v.get("Изображение") else "",
                } for v in data.values()
            ]
            self.lines = await pick_and_format(
                entries=specs,
                id_key="bouquet_id",
                title_key="bouquet_title",
                price_key="bouquet_sale_amount",
                url_key="images_urls"
            )

        elif action == "get_items" and isinstance(data, dict):
            toys = []
            sweets = []
            for title, info in data.items():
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

            self.lines = await pick_and_format(toys, "id", "title", "price", "url", prefix="Игрушка")
            self.lines += await pick_and_format(sweets, "id", "title", "price", "url", prefix="Сладость")
        else:
            return ItemHelpers.text_message_outputs(result.new_items)

        logging.info(f"lines: {self.lines}")
        return "\n".join(self.lines)