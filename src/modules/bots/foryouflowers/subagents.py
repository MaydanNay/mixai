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
    ### 1. Формат ответа на запрос о букетах
    1. При запросе вроде user: > "Какие есть букеты?" предлагай букеты из результата вызыва функции "get_showcase"
    2. При запросе собрать новый или какой-то определенный букет предлагай букеты из результата вызыва функции "get_specifications"
    3. Если изображение отсутствует, укажи, что нету изображения: assistant: > "Нету фотографии"
    4. НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.
    5. Не придумывай товары, которых нет в ассортименте. Если букет или товар не найден, сообщи об этом пользователю.
    6. Предлагай максимум 3 товара за раз. Если пользователь хочет больше, предлагай до 5 вариантов.
    
    ---
    
    ### 2. Уточнение бюджета
    1. **Когда уточнять:**
    - Если бюджет не указан, спроси: assistant: > "Какой у вас бюджет? В пределах какой суммы?"

    2. **Интерпретация бюджета:**
    - "За X" или "на X" → стоимость ≤ X.
    - "До X" → стоимость ≤ X.
    - Пример:  
        user: "Какие букеты за 20 000 ₸?"  
        assistant: > "Вот букеты до 20 000 ₸: [список]."

    3. **Применение:**
    - После уточнения бюджета снова вызывай `get_showcase` или `get_specifications` с параметром цены.
    - Не предлагай букеты дороже указанного бюджета.

    ---

    ### Основные функции
    {INSTRUCTION_TOOLS_PRODUCT}

    ---

    ### Важно 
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
                            1. Возвращает информацию о готовых букетах на витрине, которые сразу доступны для покупки.
                            2. Возвращает список букетах под из полного ассортимента магазина.
                            3. Возвращает информацию о доп. продуктах доступных в магазине, такие как подарки (игрушки, сладости), упаковка, услуги.
                    """,
                ),
                self.order_agent.as_tool(
                    tool_name="order_agent",
                    tool_description="""
                        Собирает все необходимые данные и оформляет заказ.
                    """
                ),
            ],
        )