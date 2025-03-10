import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from openai import AsyncOpenAI
from database.db_utils import execute_query

class OpenAIConnector():

    def __init__(self, assistant_id: str, instructions: str, tools: list) -> None:
        self.assistant_id: str = assistant_id
        self.instructions: str = instructions
        self.tools: list = tools
        
        # Используем асинхронную блокировку для работы в асинхронном контексте
        self.thread_lock: asyncio.Lock = asyncio.Lock()
        self.thread_status: dict = {}
        self.user_threads: dict = {}

        self.openai_key: str = os.getenv('OPENAI_KEY')
        if not self.openai_key:
            logging.error("OPENAI_KEY environment variable is not set.")
            raise ValueError("OPENAI_KEY environment variable is not set.")
        self.client: AsyncOpenAI = AsyncOpenAI(api_key=self.openai_key)

    def get_client(self) -> AsyncOpenAI:
        return self.client

    async def get_or_create_thread(self, bot_id: str, user_id: str) -> str:
        # Проверка кеша с использованием асинхронной блокировки
        async with self.thread_lock:
            if user_id in self.user_threads:
                logging.info(f"Thread ID найден в кеше: {self.user_threads[user_id]}\n")
                return self.user_threads[user_id]

        query: str = "SELECT thread_id, created_at FROM bot_users WHERE user_id = $1;"
        result = await execute_query(query, (user_id,), fetch=True)
        if result and result[0][0]:
            thread_id: str = result[0][0]
            created_at = result[0][1]

            # Проверяем, если запись старше 14 дней
            if created_at < datetime.now(timezone.utc) - timedelta(days=1):
                logging.info("Старый thread, создается новый thread_id, так как created_at > 14 дней\n")
                try:
                    # Создаем новый thread через API
                    thread = await self.get_client().beta.threads.create()
                    thread_id = thread.id
                    logging.info(f"Создан новый thread: {thread_id}\n")
                    
                    # Обновляем запись в таблице bot_users: новый thread_id и обновляем created_at
                    sql_query = '''
                    UPDATE bot_users
                    SET thread_id = $2, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = $1;
                    '''
                    await execute_query(sql_query, (user_id, thread_id))
                except Exception as e:
                    logging.error(f"Ошибка при создании нового thread через API: {e}")
                    raise RuntimeError(f"Ошибка создания thread: {e}")
            else:
                logging.info(f"Thread ID найден в БД и он актуален: {thread_id}\n")
        else:
            try:
                # Если записи нет, создаем новый thread
                thread = await self.get_client().beta.threads.create()
                thread_id = thread.id
                logging.info(f"Создан новый thread: {thread_id}\n")

                # SQL-запрос для вставки или обновления thread_id в таблице bot_users
                sql_query = '''
                INSERT INTO bot_users (bot_id, user_id, thread_id, created_at, updated_at)
                VALUES ($1, $2, $3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (bot_id, user_id)
                DO UPDATE SET thread_id = EXCLUDED.thread_id,
                            updated_at = CURRENT_TIMESTAMP;
                '''
                await execute_query(sql_query, (bot_id, user_id, thread_id))
            except Exception as e:
                logging.error(f"Ошибка при создании thread через API: {e}")
                raise RuntimeError(f"Ошибка создания thread: {e}")
            
        # Обновляем кеш thread_id
        async with self.thread_lock:
            self.user_threads[user_id] = thread_id
        return thread_id

    async def send_assistant_message(self, thread_id: str, content: str) -> None:
        try:
            await self.get_client().beta.threads.messages.create(
                thread_id,
                role="user",
                content=content
            )
        except Exception as e:
            logging.error(f"Ошибка при отправке сообщения: {e}")
            raise

    async def start_assistant_run(self, thread_id: str) -> str:
        try:
            run = await self.get_client().beta.threads.runs.create(
                thread_id,
                assistant_id=self.assistant_id,
                instructions=self.instructions,
                tools=self.tools
            )
            return run.id
        except Exception as e:
            logging.error(f"Ошибка при запуске ассистента: {e}")
            raise

    async def retrieve_run_status(self, thread_id: str, run_id: str) -> dict:
        try:
            run_data = await self.get_client().beta.threads.runs.retrieve(
                thread_id=thread_id,
                run_id=run_id
            )
            return run_data
        except Exception as e:
            logging.error(f"Ошибка при получении статуса запуска: {e}")
            raise
        
    async def submit_tool_outputs(self, thread_id: str, run_id: str, tools_output: list) -> None:
        try:
            await self.get_client().beta.threads.runs.submit_tool_outputs(
                thread_id=thread_id,
                run_id=run_id,
                tool_outputs=tools_output
            )
        except Exception as e:
            logging.error(f"Ошибка при отправке результатов инструментов: {e}")
            raise