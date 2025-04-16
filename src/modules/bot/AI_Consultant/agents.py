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
            name="Агент казахского языка",
            instructions="Ты должен отвечать на сообщения пользователя строго на казахском языке",
            model="gpt-4.1-nano"
        )

        self.web_search_agent = Agent(
            name="Агент по поиску в интернете",
            instructions="Ты должен анализировать карусель по url от Instagram и выдавать описание всех изображений",
            tools=[WebSearchTool()],
        )

        self.order_agent = Agent(
            name="Агент для оформления заказа",
            instructions="""
                Ты должен собрать данные от пользователя, проверить их и оформить заказ, используя order_data_collection.
                Убедись, что все обязательные параметры (bouquet_id, bouquet_name, bouquet_type и т.д.) заполнены корректно.
            """,
            tools=[order_data_collection],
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