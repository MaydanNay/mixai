import logging
from agents import Agent, WebSearchTool

from src.modules.bot.utils.retry import retry_async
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
            handoff_description="Этот агент специализируется на общении с клиентами на казахском языке",
            instructions="""
                Ты должен вести диалог с пользователем строго на казахском языке. 
                Если пользователь пишет на другом языке, или если запрос требует действий другого агента (например, оформления заказа), передай управление главному агенту. 
                Сохраняй профессиональный и дружелюбный тон.
            """,
            model="gpt-4.1-nano"
        )

        self.web_search_agent = Agent(
            name="web_search_agent",
            handoff_description="Этот агент специализируется на поиске в интернете",
            instructions="Ты должен анализировать карусель по url от Instagram и выдавать описание всех изображений",
            tools=[WebSearchTool()],
            model="gpt-4.1-nano"
        )

        self.order_agent = Agent(
            name="order_agent",
            handoff_description="Этот агент специализируется на оформлении заказов пользователей",
            instructions="""
                Ты должен оформить заказ, выполнив следующие шаги:
                1. Собери от пользователя данные: bouquet_id (целое число), bouquet_title (строка), bouquet_type (например, 'свадебный' или 'праздничный'), адрес доставки, время доставки.
                2. Проверь, что все обязательные параметры заполнены и корректны:
                - bouquet_id: не пустое и больше 0.
                - bouquet_title: не пустое.
                - bouquet_type: соответствует доступным типам.
                - адрес доставки: строка с реальным адресом.
                - время доставки: дата и время в будущем.
                3. Если данные неполные или некорректны, вежливо попроси пользователя исправить, например: 
                'Пожалуйста, укажите bouquet_id' или 'Уточните время доставки, оно должно быть в будущем'.
                4. После проверки оформи заказ с помощью order_data_collection.
                Если задача выходит за рамки оформления (например, вопрос о товаре), передай управление главному агенту.
            """,
            tools=[order_data_collection],
            model="gpt-4.1-nano"
        )

from agents.voice.models.openai_stt import OpenAISTTModel, AudioInput, STTModelSettings

class YourClass:
    async def transcribe_audio(self, audio_path: str) -> str:
        """
        Транскрибирует аудиофайл, используя модель Whisper от OpenAI через Agent SDK.
        Args:
            audio_path (str): Путь к аудиофайлу для транскрибации.
        Returns:
            str: Текст транскрипции.
        Raises:
            Exception: Если произошла ошибка при транскрибации.
        """
        try:
            # Создаем экземпляр модели OpenAISTTModel
            model = OpenAISTTModel(model="whisper-1", openai_client=self.client)
            
            # Открываем аудиофайл и создаем AudioInput
            with open(audio_path, "rb") as audio_file:
                audio_input = AudioInput(file=audio_file)
                
                # Выполняем транскрибацию с использованием retry_async
                transcript = await retry_async(
                    model.transcribe,
                    input=audio_input,
                    settings=STTModelSettings(),
                    trace_include_sensitive_data=False,
                    trace_include_sensitive_audio_data=False
                )
            
            logging.info(f"Транскрипция успешно выполнена для файла: {audio_path}")
            return transcript
        except Exception as e:
            logging.error(f"Ошибка при транскрибации аудио ({audio_path}): {e}")
            raise