from agents import Agent
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.foryouflowers.business_info import BUSINESS_INFO
from src.modules.bots.foryouflowers.agent_instructions import INSTRUCTION_BASE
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