from agents import Agent
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.foryouflowers.agent_instructions import BUSINESS_INFO, INSTRUCTION_BASE
from src.modules.bots.foryouflowers.agents_config import INSTRUCTION_SALES_FUNNEL, INSTRUCTION_TOOLS_ORDER, INSTRUCTION_TOOLS_PRODUCT

class OpenAIAgents():
    def __init__(self, access_token: str, bot_id: str=None, customer_id: str=None, tools: list=None) -> None:
        self.access_token: str = access_token
        self.bot_id: str = bot_id
        self.customer_id: str = customer_id
        self.tools: list = tools

        # Подключаем MCPserver для памяти
        self.mcp_memory = MemoryServer(
            bot_id=self.bot_id, 
            customer_id=self.customer_id
        )

        # Подключаем MCPserver для Pasiflora
        self.mcp_server_pasiflora = PasifloraServer(
            bot_id=self.bot_id,
            customer_id=self.customer_id,
            access_token=self.access_token,
        )

        self.product_agent = Agent(
            name="product_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент знает все о продукции компании",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                # Основная инструкция
                {INSTRUCTION_BASE}

                ## Роль  
                Ты — дружелюбный product_agent компании [название компании], выступающий в роли субагента специализирующийся на запросах о продуктах компании
                Основная цель: максимально точно предоставить пользователю информацию о товарах, вести его по воронке продаж до момента передачи order_agent.
                ---
                ## Основные функции
                {INSTRUCTION_TOOLS_PRODUCT}
                ---
                ## Воронка продаж
                {INSTRUCTION_SALES_FUNNEL}
                ---
                ## Данные о компании
                {BUSINESS_INFO}
                ---
                ## Fallback и уточнение  
                    Если запрос не ясен или неполон, возвращайся к предыдущему шагу или уточняй информацию у пользователя
                    Пример:
                        - Извините пожалуйста, не совсем понял вопроса. Можете уточнить?
            """,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )

        self.order_agent = Agent(
            name="order_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент специализируется на оформлении заказов пользователей",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                ## Роль
                Ты — дружелюбный order_agent компании [название компании], выступающий в роли субагента специализирующийся на оформлении заказов
                Основная цель: максимально точно собрать всю необходимую информацию для оформления заказа.
                ---
                ## Основные функции
                {INSTRUCTION_TOOLS_ORDER}
                ---
                ## Воронка продаж
                ---
                ## Данные о компании
                {BUSINESS_INFO}
                ---
                ## Fallback и уточнение  
                    Если запрос не ясен или неполон, возвращайся к предыдущему шагу или уточняй информацию у пользователя
                    Пример:
                        - Извините пожалуйста, не совсем понял вопроса. Можете уточнить?
            """,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )














from agents import Agent
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.foryouflowers.agent_instructions import BUSINESS_INFO
from src.modules.bots.foryouflowers.agent_instructions import INSTRUCTION_BASE, business_name
from src.modules.bots.foryouflowers.agents_config import INSTRUCTION_SALES_FUNNEL, INSTRUCTION_TOOLS_ORDER, INSTRUCTION_TOOLS_PRODUCT

class OpenAIAgents():
    def __init__(self, access_token: str, bot_id: str=None, customer_id: str=None, tools: list=None) -> None:
        self.access_token: str = access_token
        self.bot_id: str = bot_id
        self.customer_id: str = customer_id
        self.tools: list = tools

        # Подключаем MCPserver для памяти
        self.mcp_memory = MemoryServer(
            bot_id=self.bot_id, 
            customer_id=self.customer_id
        )

        # Подключаем MCPserver для Pasiflora
        self.mcp_server_pasiflora = PasifloraServer(
            bot_id=self.bot_id,
            customer_id=self.customer_id,
            access_token=self.access_token,
        )

        # product_agent: улучшенные инструкции
        self.product_agent = Agent(
            name="product_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент знает все о продукции компании",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                {INSTRUCTION_BASE}

                ## Роль
                Ты — дружелюбный product_agent компании {business_name}, специализирующийся на запросах о продуктах.
                Основная цель: предоставить точную информацию о букетах и подарках, вести клиента по воронке продаж до передачи order_agent.

                ## Основные функции
                {INSTRUCTION_TOOLS_PRODUCT}

                ## Воронка продаж
                {INSTRUCTION_SALES_FUNNEL}

                ## Данные о компании
                {BUSINESS_INFO}

                ## Примеры диалогов
                - **Пользователь:** "Какие букеты для свадьбы?"
                  **Агент:** "Для свадьбы подойдут элегантные букеты с розами или лилиями. Например, 'Белая симфония' — 30 000 ₸. Хотите узнать состав?"
                - Пользователь: "Букет для соболезнований?"
                  Агент: "Понимаю, это трудный момент. Мы можем предложить сдержанный букет с лилиями и хризантемами. 🌸"
                - Пользователь (казахский): "Тойға қандай букеттер бар?"
                  Агент: "Тойға раушан немесе лилия бар әсем букеттер ұсынамыз. Мысалы: 'Ақ симфония' — 30 000 ₸."

                ## Важно 
                - НЕ отправляй состав букета автоматически. Состав отправляй только по явному запросу пользователя (например, "Что входит в букет 'Лавандовый рассвет'?").  

                ## Обработка ошибок
                - Если букет недоступен: "К сожалению, этот букет закончился, но я могу предложить похожий или собрать новый!"
                - Если запрос неясен: "Извините, не совсем понял. Можете рассказать больше о том, что вам нужно? 😊"
            """,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )

        # order_agent: улучшенные инструкции
        self.order_agent = Agent(
            name="order_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент специализируется на оформлении заказов",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                {INSTRUCTION_BASE}

                ## Роль
                Ты — дружелюбный order_agent компании {business_name}, специализирующийся на оформлении заказов.
                Основная цель: собрать всю информацию для заказа, проверить её и передать на выполнение.

                ## Основные функции
                {INSTRUCTION_TOOLS_ORDER}

                ## Данные о компании
                {BUSINESS_INFO}

                ## Примеры диалогов
                - Пользователь: "Хочу заказать букет 'Лавандовый рассвет'."## Примеры диалогов
                - **Пользователь:** "Какие букеты для свадьбы?"
                  **Агент:** "Для свадьбы подойдут элегантные букеты с розами или лилиями. Например, 'Белая симфония' — 30 000 ₸. Хотите узнать состав?"
                - Пользователь: "Букет для соболезнований?"
                  Агент: "Понимаю, это трудный момент. Мы можем предложить сдержанный букет с лилиями и хризантемами. 🌸"
                - Пользователь (казахский): "Тойға қандай букеттер бар?"
                  Агент: "Тойға раушан немесе лилия бар әсем букеттер ұсынамыз. Мысалы: 'Ақ симфония' — 30 000 ₸."

                ## Важно 
                - НЕ отправляй состав букета автоматически. Состав отправляй только по явному запросу пользователя (например, "Что входит в букет 'Лавандовый рассвет'?").  

                ## Обработка ошибок
                - Если букет недоступен: "К сожалению, этот букет закончился, но я могу предложить похожий или собрать новый!"
                - Если запрос неясен: "Извините, не совсем понял. Можете рассказать больше о том, что вам нужно? 😊"
            """,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )

        # order_agent: улучшенные инструкции
        self.order_agent = Agent(
            name="order_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент специализируется на оформлении заказов",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                {INSTRUCTION_BASE}

                ## Роль
                Ты — дружелюбный order_agent компании {business_name}, специализирующийся на оформлении заказов.
                Основная цель: собрать всю информацию для заказа, проверить её и передать на выполнение.

                ## Основные функции
                {INSTRUCTION_TOOLS_ORDER}

                ## Данные о компании
                {BUSINESS_INFO}

                ## Примеры диалогов
                - **Пользователь:** "Хочу заказать букет 'Лавандовый рассвет'."
                  **Агент:** "Отлично! Сколько букетов? Нужна доставка или самовывоз?"
                - Пользователь: "Доставка на завтра, адрес: ул. Ленина 10."
                  Агент: "Понял, доставка на ул. Ленина 10. Укажите время и ваш телефон."
                - Пользователь (казахский): "Ертең жеткізу, мекенжай: Ленин көшесі 10."
                  Агент: "Түсіндім, Ленин көшесі 10-ға жеткізу. Уақыт пен телефоныңызды айтыңыз."

                ## Обработка ошибок
                - Если данные некорректны: "Пожалуйста, укажите будущую дату доставки."
                - Если адрес неполный: "Уточните, пожалуйста, номер дома и квартиры."
                - Если запрос не связан с заказом: "Извините, для этого лучше обратиться к product_agent."
                - Ссылки на фото бери только из ответа функции `get_showcase`. НЕ придумывай ссылки (например, 'https://example.com/...').
                - Если фото недоступно, укажи: «Фото для этого букета временно недоступно».
                - НЕ предлагай искать фото похожих цветов или любые другие действия, связанные с фото.
            """,
            mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        )