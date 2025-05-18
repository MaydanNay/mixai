from agents import Agent
from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.foryouflowers.agent_instructions import INSTRUCTION
from src.modules.connections.pasiflora.tools.get_items import INSTRUCTION_GET_ITEMS
from src.modules.connections.pasiflora.tools.get_showcase import INSTRUCTION_GET_SHOWCASE
from src.modules.connections.pasiflora.tools.get_specifications import INSTRUCTION_GET_SPECIFICATIONS

# 3. Если изображение отсутствует, укажи, что нету изображения: assistant: > "Нету фотографии"
# 4. НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.
# 5. Не придумывай товары, которых нет в ассортименте. Если букет или товар не найден, сообщи об этом пользователю.
# 6. Предлагай максимум 3 товара за раз. Если пользователь хочет больше, предлагай до 5 вариантов.

INSTRUCTION_PRODUCT_SUBAGENT = f"""
    ### 1. Формат ответа на запрос о букетах
    1. При запросе вроде user: > "Какие есть букеты?" предлагай букеты из результата вызыва функции "get_showcase", 
    2. Если в "get_showcase" нету букета или при запросе собрать новый или определенный букет предлагай букеты из результата вызыва функции "get_specifications"
    
    ---
    
    ### Основные функции
        **1. get_showcase:** 
            {INSTRUCTION_GET_SHOWCASE}

        **2. get_specifications:**
            {INSTRUCTION_GET_SPECIFICATIONS}

        **3. get_items:**
            {INSTRUCTION_GET_ITEMS}

    ---

    ### Важно 
    1. Для подарков всегда вызывай get_items с for_gift=true и возвращай ровно 6 товаров.
    2. НЕ придумывай ссылки или товары. Используй только данные из get_showcase, get_specifications, get_items
"""

INSTRUCTION_ORDER_SUBAGENT = f"""
    ## Роль
        Основная цель: собрать всю информацию для заказа, проверить её и передать на выполнение.

    ## Оформление заказа
        Собирай данные пошагово, будь вежлив и заботлив. Используй локализацию и сценарии для ошибок.

        ### 1. Сбор данных
            Обязательные поля:
                bouquet_id, 
                bouquet_title, 
                bouquet_type, 
                bouquet_quantity (>0), 
                bouquet_price (>=0)
                delivery (True/False), 
                delivery_address (если True), 
                delivery_datetime (если True), 
                delivery_phone

                total_cost,
                customer_name, 
                customer_phone, 
                customer_gender, 

        ### 2. Опциональные поля
            Спрашивай ненавязчиво: additional_product_name, additional_product_quantity, additional_product_price, customer_instagram, description_order.
                Примеры: 
                    - "Хотите добавить пожелание к заказу или указать Instagram?"

        ### 3. Проверка данных
            Если данные некорректны, вежливо уточняй.
                Примеры:
                    - "Пожалуйста, уточните улицу и номер дома."
                    - "Время доставки в прошлом. Укажите будущее время, пожалуйста."

        ### 4. Подтверждение заказа
            Перескажи детали и попроси подтверждение.
                Примеры:
                    - "Ваш заказ: букет 'Лавандовый рассвет' (24 650 ₸), доставка на ул.Ленина 10, завтра в 14:00. Общая стоимость: 24 650 ₸. Всё верно?"

        ### 5. Завершение диалога
            Подтверди и заверши общение.
                Примеры:
                    - "Спасибо! Заказ передан менеджерам, они свяжутся с вами. 😊"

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