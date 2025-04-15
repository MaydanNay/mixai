import os
import asyncio
import logging
from dotenv import load_dotenv
from openai import AsyncOpenAI
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn
from src.modules.bot.utils.retry import retry_async

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

class OpenAIConnector:
    def __init__(self, assistant_id: str=None, instructions: str=None, tools: list=None) -> None:
        self.assistant_id: str = assistant_id
        self.instructions: str = instructions
        self.tools: list = tools
        
        # Асинхронная блокировка для синхронизации доступа к кэшу потоков
        self.thread_lock: asyncio.Lock = asyncio.Lock()
        self.user_threads: dict[tuple[str, str], str] = {}
        
        self.openai_key: str = os.getenv('OPENAI_KEY')
        if not self.openai_key:
            logging.error("OPENAI_KEY environment variable is not set.")
            raise ValueError("OPENAI_KEY environment variable is not set.")
        self.client: AsyncOpenAI = AsyncOpenAI(api_key=self.openai_key)
        self.db_conn = db_conn

    # Создает ассистента через OpenAI API и возвращает результат
    async def create_assistant(self, bot_name: str, instructions: str, model: str) -> dict:
        try:
            assistant = await retry_async(
                self.client.beta.assistants.create,
                name=bot_name,
                instructions=instructions,
                tools=[{"type": "file_search"}],
                tool_resources={"file_search": {"vector_store_ids": ["vs_123"]}},
                model=model
            )
            return assistant
        except Exception as e:
            logging.error(f"Ошибка при создании ассистента: {e}")
            raise

    # Обновляет ассистента через OpenAI API с новыми инструкциями
    async def update_assistant(self, assistant_id: str, new_instructions: str) -> dict:
        try:
            updated_assistant = await retry_async(
                self.client.beta.assistants.update,
                assistant_id=assistant_id,
                instructions=new_instructions
            )
            logging.info(f"Ассистент успешно обновлен: {updated_assistant}")
            return updated_assistant
        except Exception as e:
            logging.error(f"Ошибка при обновлении ассистента: {e}")
            raise

    # Получает или создаёт thread_id для указанных bot_id и customer_id
    async def get_or_create_thread(self, bot_id: str, customer_id: str) -> str:
        cache_key = (bot_id, customer_id)

        # Проверяем кэш с использованием асинхронной блокировки
        async with self.thread_lock:
            if cache_key in self.user_threads:
                logging.info(f"[bot_id={bot_id} customer_id={customer_id}] Thread ID найден в кеше: {self.user_threads[cache_key]}")
                return self.user_threads[cache_key]

        # Выбираем запись из БД с учетом bot_id и customer_id
        query: str = "SELECT thread_id, created_at FROM bots.bot_customers WHERE bot_id = $1 AND customer_id = $2;"
        result = await self.db_conn.execute_query(query, (bot_id, customer_id), fetch=True)
        if result and result[0][0]:
            thread_id: str = result[0][0]
            created_at = result[0][1]

            # Если запись старше 14 дней, создаем новый thread
            if created_at < datetime.now(timezone.utc) - timedelta(days=14):
                logging.info(f"[bot_id={bot_id} customer_id={customer_id}] Старый thread (created_at > 14 дней), создается новый thread_id.")
                try:
                    thread = await retry_async(self.client.beta.threads.create)
                    thread_id = thread.id
                    logging.info(f"[bot_id={bot_id} customer_id={customer_id}] Создан новый thread: {thread_id}")
                    
                    sql_query = '''
                        UPDATE bots.bot_customers
                        SET thread_id = $3, updated_at = CURRENT_TIMESTAMP
                        WHERE bot_id = $1 AND customer_id = $2;
                    '''
                    await self.db_conn.execute_query(sql_query, (bot_id, customer_id, thread_id))
                except Exception as e:
                    logging.error(f"[bot_id={bot_id} customer_id={customer_id}] Ошибка при создании нового thread через API: {e}")
                    raise RuntimeError(f"Ошибка создания thread: {e}")
            else:
                logging.info(f"[bot_id={bot_id} customer_id={customer_id}] Thread ID найден в БД и он актуален: {thread_id}")
        else:
            try:
                # Если записи нет, создаем новый thread
                thread = await retry_async(self.client.beta.threads.create)
                thread_id = thread.id
                logging.info(f"[bot_id={bot_id} customer_id={customer_id}] Создан новый thread: {thread_id}")

                sql_query = '''
                    INSERT INTO bots.bot_customers (bot_id, customer_id, thread_id, created_at, updated_at)
                    VALUES ($1, $2, $3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    ON CONFLICT (bot_id, customer_id)
                    DO UPDATE SET thread_id = EXCLUDED.thread_id,
                                updated_at = CURRENT_TIMESTAMP;
                '''
                await self.db_conn.execute_query(sql_query, (bot_id, customer_id, thread_id))
            except Exception as e:
                logging.error(f"[bot_id={bot_id} customer_id={customer_id}] Ошибка при создании thread через API: {e}")
                raise RuntimeError(f"Ошибка создания thread: {e}")
            
        # Обновляем кэш
        async with self.thread_lock:
            self.user_threads[cache_key] = thread_id
        return thread_id

    # Отправляет сообщение пользователя на в определенный thread_id.
    async def send_assistant_message(self, thread_id: str, content: str) -> None:
        try:
            await retry_async(
                self.client.beta.threads.messages.create, 
                thread_id, 
                role="user", 
                content=content
            )
        except Exception as e:
            # logging.error(f"[thread_id={thread_id}] Ошибка при отправке сообщения ассистента: {e}")
            # raise
            if "while a run" in str(e):
                logging.info(f"[thread_id={thread_id}] Обнаружена ошибка активного run, отменяем текущие запуски и повторяем отправку сообщения.")
                await self.cancel_active_run(thread_id)
                try:
                    await retry_async(
                        self.client.beta.threads.messages.create, 
                        thread_id, 
                        role="user", 
                        content=content
                    )
                except Exception as e2:
                    logging.error(f"[thread_id={thread_id}] Повторная отправка сообщения завершилась ошибкой: {e2}")
                    raise RuntimeError(f"Ошибка при повторной отправке сообщения после отмены активного run: {e2}")
            else:
                logging.error(f"[thread_id={thread_id}] Ошибка при отправке сообщения: {e}")
                raise

    # Отменяет все активные запуски (run) для заданного thread_id
    async def cancel_active_run(self, thread_id: str) -> None:
        try:
            # Предполагается, что метод list возвращает объект с полем data
            runs = await retry_async(self.client.beta.threads.runs.list, thread_id)
            if runs and hasattr(runs, "data"):
                for run in runs.data:
                    if run.status in ["queued", "in_progress", "requires_action"]:
                        logging.info(f"[thread_id={thread_id}] Отмена активного запуска {run.id}")
                        await retry_async(self.client.beta.threads.runs.cancel, thread_id=thread_id, run_id=run.id)
        except Exception as e:
            logging.error(f"[thread_id={thread_id}] Ошибка при отмене активного запуска: {e}")
            raise

    # Запускает ассистента для обработки сообщения пользователя в определенном thread_id
    async def start_assistant_run(self, thread_id: str) -> str:
        try:
            run = await retry_async(
                self.client.beta.threads.runs.create,
                thread_id,
                assistant_id=self.assistant_id,
                instructions=self.instructions,
                tools=self.tools,
                stream=True
            )

            final_tool_calls = {}
            run_id = None  # Можно сохранить идентификатор run, если он доступен в первом фрагменте

            async for chunk in run:
                delta = chunk.choices[0].delta
                print(delta.tool_calls)
                # Если run_id ещё не установлен, попытайтесь установить его из первого фрагмента
                if not run_id and hasattr(chunk, "id"):
                    run_id = chunk.id

                # Обрабатываем tool_calls
                if delta.tool_calls:
                    for tool_call in delta.tool_calls:
                        index = tool_call.index
                        if index not in final_tool_calls:
                            final_tool_calls[index] = tool_call
                        else:
                            final_tool_calls[index].function.arguments += tool_call.function.arguments

            print("Final tool calls:", final_tool_calls)
            return run_id
        except Exception as e:
            logging.error(f"[thread_id={thread_id}] Ошибка при запуске ассистента: {e}")
            raise

            # # Если ошибка связана с уже активным запуском, пробуем отменить активный run и повторить попытку
            # if "while a run" in str(e):
            #     logging.info(f"[thread_id={thread_id}] Обнаружен активный запуск, отменяем его и повторяем запуск.")
            #     await self.cancel_active_run(thread_id)
            #     try:
            #         run = await retry_async(
            #             self.client.beta.threads.runs.create,
            #             thread_id,
            #             assistant_id=self.assistant_id,
            #             instructions=self.instructions,
            #             tools=self.tools
            #         )
            #         return run.id
            #     except Exception as e2:
            #         logging.error(f"[thread_id={thread_id}] Повторный запуск ассистента завершился ошибкой: {e2}")
            #         raise RuntimeError(f"Ошибка запуска ассистента после отмены активного run: {e2}")
            # else:
            #     raise

    # Извлекает статус запуска ассистента для дальнейшей проверки
    async def retrieve_run_status(self, thread_id: str, run_id: str) -> dict:
        try:
            run_data = await retry_async(
                self.client.beta.threads.runs.retrieve,
                thread_id=thread_id,
                run_id=run_id
            )
            return run_data
        except Exception as e:
            logging.error(f"[thread_id={thread_id} run_id={run_id}] Ошибка при получении статуса запуска: {e}")
            raise   

    # Отправляет результаты выполнения инструментов для указанного thread_id и run_id
    async def submit_tool_outputs(self, thread_id: str, run_id: str, tools_output: list) -> None:
        try:
            await retry_async(
                self.client.beta.threads.runs.submit_tool_outputs,
                thread_id=thread_id,
                run_id=run_id,
                tool_outputs=tools_output
            )
        except Exception as e:
            logging.error(f"[thread_id={thread_id} run_id={run_id}] Ошибка при отправке результатов инструментов: {e}")
            raise

    # Транскрибирует аудиофайл, используя модель Whisper от OpenAI.
    async def transcribe_audio(self, audio_path: str) -> str:
        try:
            with open(audio_path, "rb") as audio_file:
                transcript = await retry_async(
                    self.client.audio.transcriptions.create,
                    model="whisper-1",
                    file=audio_file,
                    response_format="text"
                )
            logging.info(f"Транскрипция успешно выполнена для файла: {audio_path}")
            return transcript
        except Exception as e:
            logging.error(f"Ошибка при транскрибации аудио ({audio_path}): {e}")
            raise

openai_connector = OpenAIConnector()
