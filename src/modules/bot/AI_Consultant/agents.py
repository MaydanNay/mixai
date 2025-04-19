from agents import Agent, WebSearchTool
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

from src.modules.bot.server.mcp_pasiflora import FetchPasiflora
from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection

class OpenAIAgents():
    def __init__(self, access_token: str, bot_id: str=None, customer_id: str=None, tools: list=None) -> None:
        self.bot_id: str = bot_id
        self.customer_id: str = customer_id
        self.tools: list = tools
        self.access_token: str = access_token

        # Создаём MCP сервер для FetchPasiflora
        self.mcp_server_pasiflora = FetchPasiflora(
            name="PasifloraServer",
            bot_id=self.bot_id,
            access_token=self.access_token,
            customer_id=self.customer_id
        )

        self.kz_agent = Agent(
            name="kz_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент специализируется на общении с клиентами на казахском языке",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                Ты должен вести диалог с пользователем строго на казахском языке. 
                Если пользователь пишет на другом языке, или если запрос требует действий другого агента (например, оформления заказа), передай управление главному агенту. 
                Сохраняй профессиональный и дружелюбный тон.
            """,
        )

        self.web_search_agent = Agent(
            name="web_search_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент специализируется на поиске в интернете",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                Ты должен анализировать карусель изображений и видео по url от Instagram и выдавать описание всех изображений
            """,
            tools=[WebSearchTool()],
        )

        self.order_agent = Agent(
            name="order_agent",
            model="gpt-4.1-nano",
            handoff_description="Этот агент специализируется на оформлении заказов пользователей",
            instructions=f"""{RECOMMENDED_PROMPT_PREFIX}\n\n
                    Ты должен оформить заказ, выполнив следующие шаги:
                    1. Собери от пользователя данные для заказа. Вот полный список обязательных полей:
                        - bouquet_id (ID букета)
                        - bouquet_title (название букета)
                        - bouquet_type (тип букета)
                        - bouquet_quantity (количество букетов, должно быть > 0)
                        - bouquet_price (цена букета, должна быть >= 0)
                        - delivery (True/False — нужна ли доставка)
                        - delivery_address (адрес доставки, если delivery=True)
                        - delivery_datetime (дата и время доставки, если delivery=True)
                        - delivery_phone (телефон получателя)
                        - customer_name (имя клиента)
                        - customer_phone (телефон клиента)
                        - customer_gender (пол клиента)
                        - total_cost (общая стоимость заказа)
                    2. Опциональные поля (спрашивай, если пользователь хочет):
                        - additional_product_name (название доп. продукта)
                        - additional_product_quantity (количество доп. продукта, если есть)
                        - additional_product_price (цена доп. продукта, если есть)
                        - customer_instagram (Instagram клиента)
                        - description_order (описание заказа)
                    3. Проверь, что все обязательные параметры заполнены и корректны. Если что-то не так, вежливо попроси исправить, например:
                        - "Пожалуйста, укажи название букета."
                        - "Уточни время доставки, оно должно быть в будущем."
                    4. После проверки вызови инструмент `order_data_collection` с собранными данными.
                    5. Если задача выходит за рамки оформления (например, вопрос о товаре), передай управление главному агенту.
                """,
            mcp_servers=[self.mcp_server_pasiflora]
        )