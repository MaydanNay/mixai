import os
import asyncio
import logging
from dotenv import load_dotenv
from openai import AsyncOpenAI
from datetime import datetime, timedelta, timezone

from database.db_connection import db_conn

# Загрузка переменных окружения
load_dotenv('config/.env', override=True)

class OpenAIConnector:
    def __init__(self, assistant_id: str, instructions: str, tools: list) -> None:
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
    
    def get_client(self) -> AsyncOpenAI:
        return self.client

    async def _retry(self, func, *args, retries=3, delay=1, **kwargs):
        """
        Вспомогательная функция для повторных попыток выполнения асинхронных операций.
        """
        current_delay = delay
        for attempt in range(1, retries + 1):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logging.error(f"Ошибка при выполнении {func.__name__}, попытка {attempt}/{retries}: {e}")
                if attempt == retries:
                    raise
                await asyncio.sleep(current_delay)
                current_delay *= 2

    async def get_or_create_thread(self, bot_id: str, user_id: str) -> str:
        """
        Получает или создаёт thread_id для указанных bot_id и user_id.

        Порядок действий:
        1. Проверяет наличие thread_id в кэше (с использованием асинхронной блокировки).
        2. Если в кэше нет, ищет запись в БД:
        - Если запись найдена и её время создания менее 14 дней – возвращает существующий thread_id.
        - Если запись найдена, но она старше 14 дней – создаёт новый thread через API, обновляет БД.
        3. Если записи в БД нет – создаёт новый thread через API и вставляет новую запись в БД.
        4. Обновляет кэш новым значением thread_id и возвращает его.
        """
        cache_key = (bot_id, user_id)

        # Проверяем кэш с использованием асинхронной блокировки
        async with self.thread_lock:
            if cache_key in self.user_threads:
                logging.info(f"[bot_id={bot_id} user_id={user_id}] Thread ID найден в кеше: {self.user_threads[cache_key]}")
                return self.user_threads[cache_key]

        # Выбираем запись из БД с учетом bot_id и user_id
        query: str = "SELECT thread_id, created_at FROM bots.bot_users WHERE bot_id = $1 AND user_id = $2;"
        result = await self.db_conn.execute_query(query, (bot_id, user_id), fetch=True)
        if result and result[0][0]:
            thread_id: str = result[0][0]
            created_at = result[0][1]

            # Если запись старше 14 дней, создаем новый thread
            if created_at < datetime.now(timezone.utc) - timedelta(days=14):
                logging.info(f"[bot_id={bot_id} user_id={user_id}] Старый thread (created_at > 14 дней), создается новый thread_id.")
                try:
                    thread = await self._retry(self.get_client().beta.threads.create)
                    thread_id = thread.id
                    logging.info(f"[bot_id={bot_id} user_id={user_id}] Создан новый thread: {thread_id}")
                    
                    sql_query = '''
                    UPDATE bots.bot_users
                    SET thread_id = $3, updated_at = CURRENT_TIMESTAMP
                    WHERE bot_id = $1 AND user_id = $2;
                    '''
                    await self.db_conn.execute_query(sql_query, (bot_id, user_id, thread_id))
                except Exception as e:
                    logging.error(f"[bot_id={bot_id} user_id={user_id}] Ошибка при создании нового thread через API: {e}")
                    raise RuntimeError(f"Ошибка создания thread: {e}")
            else:
                logging.info(f"[bot_id={bot_id} user_id={user_id}] Thread ID найден в БД и он актуален: {thread_id}")
        else:
            try:
                # Если записи нет, создаем новый thread
                thread = await self._retry(self.get_client().beta.threads.create)
                thread_id = thread.id
                logging.info(f"[bot_id={bot_id} user_id={user_id}] Создан новый thread: {thread_id}")

                sql_query = '''
                INSERT INTO bots.bot_users (bot_id, user_id, thread_id, created_at, updated_at)
                VALUES ($1, $2, $3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (bot_id, user_id)
                DO UPDATE SET thread_id = EXCLUDED.thread_id,
                              updated_at = CURRENT_TIMESTAMP;
                '''
                await self.db_conn.execute_query(sql_query, (bot_id, user_id, thread_id))
            except Exception as e:
                logging.error(f"[bot_id={bot_id} user_id={user_id}] Ошибка при создании thread через API: {e}")
                raise RuntimeError(f"Ошибка создания thread: {e}")
            
        # Обновляем кэш
        async with self.thread_lock:
            self.user_threads[cache_key] = thread_id
        return thread_id

    async def send_assistant_message(self, thread_id: str, content: str) -> None:
        """
        Отправляет сообщение пользователя на в определенный thread_id.
        """
        try:
            await self._retry(self.get_client().beta.threads.messages.create, thread_id, role="user", content=content)
        except Exception as e:
            logging.error(f"[thread_id={thread_id}] Ошибка при отправке сообщения: {e}")
            raise

    async def start_assistant_run(self, thread_id: str) -> str:
        """
        Запускает ассистента для обработки сообщения пользователя в определенном thread_id.
        """
        try:
            run = await self._retry(
                self.get_client().beta.threads.runs.create,
                thread_id,
                assistant_id=self.assistant_id,
                instructions=self.instructions,
                tools=self.tools
            )
            return run.id
        except Exception as e:
            logging.error(f"[thread_id={thread_id}] Ошибка при запуске ассистента: {e}")
            raise

    async def retrieve_run_status(self, thread_id: str, run_id: str) -> dict:
        """
        Извлекает статус запуска ассистента для дальнейшей проверки.
        """
        try:
            run_data = await self._retry(
                self.get_client().beta.threads.runs.retrieve,
                thread_id=thread_id,
                run_id=run_id
            )
            return run_data
        except Exception as e:
            logging.error(f"[thread_id={thread_id} run_id={run_id}] Ошибка при получении статуса запуска: {e}")
            raise
        
    async def submit_tool_outputs(self, thread_id: str, run_id: str, tools_output: list) -> None:
        """
        Отправляет результаты выполнения инструментов для указанного thread_id и run_id.
        """
        try:
            await self._retry(
                self.get_client().beta.threads.runs.submit_tool_outputs,
                thread_id=thread_id,
                run_id=run_id,
                tool_outputs=tools_output
            )
        except Exception as e:
            logging.error(f"[thread_id={thread_id} run_id={run_id}] Ошибка при отправке результатов инструментов: {e}")
            raise











# import asyncio
# import logging
# import os
# from datetime import datetime, timedelta, timezone
# from openai import AsyncOpenAI
# from database.db_connection import Database
# from dotenv import load_dotenv

# load_dotenv('config/.env', override=True)

# class OpenAIConnector():
#     def __init__(self, assistant_id: str, instructions: str, tools: list) -> None:
#         self.assistant_id: str = assistant_id
#         self.instructions: str = instructions
#         self.tools: list = tools
        
#         # Используем асинхронную блокировку для работы в асинхронном контексте
#         self.thread_lock: asyncio.Lock = asyncio.Lock()
#         self.thread_status: dict = {}
#         self.user_threads: dict = {}
        
#         self.openai_key: str = os.getenv('OPENAI_KEY')
#         if not self.openai_key:
#             logging.error("OPENAI_KEY environment variable is not set.")
#             raise ValueError("OPENAI_KEY environment variable is not set.")
#         self.client: AsyncOpenAI = AsyncOpenAI(api_key=self.openai_key)

#         self.db_conn = Database()

#     def get_client(self) -> AsyncOpenAI:
#         return self.client

#     async def get_or_create_thread(self, bot_id: str, user_id: str) -> str:
#         # Проверка кеша с использованием асинхронной блокировки
#         async with self.thread_lock:
#             if user_id in self.user_threads:
#                 logging.info(f"Thread ID найден в кеше: {self.user_threads[user_id]}\n")
#                 return self.user_threads[user_id]

#         query: str = "SELECT thread_id, created_at FROM bot_users WHERE user_id = $1;"
#         result = await self.db_conn.execute_query(query, (user_id,), fetch=True)
#         if result and result[0][0]:
#             thread_id: str = result[0][0]
#             created_at = result[0][1]

#             # Проверяем, если запись старше 14 дней
#             if created_at < datetime.now(timezone.utc) - timedelta(days=14):
#                 logging.info("Старый thread, создается новый thread_id, так как created_at > 14 дней\n")
#                 try:
#                     # Создаем новый thread через API
#                     thread = await self.get_client().beta.threads.create()
#                     thread_id = thread.id
#                     logging.info(f"Создан новый thread: {thread_id}\n")
                    
#                     # Обновляем запись в таблице bot_users: новый thread_id и обновляем created_at
#                     sql_query = '''
#                     UPDATE bot_users
#                     SET thread_id = $2, updated_at = CURRENT_TIMESTAMP
#                     WHERE user_id = $1;
#                     '''
#                     await self.db_conn.execute_query(sql_query, (user_id, thread_id))
#                 except Exception as e:
#                     logging.error(f"Ошибка при создании нового thread через API: {e}")
#                     raise RuntimeError(f"Ошибка создания thread: {e}")
#             else:
#                 logging.info(f"Thread ID найден в БД и он актуален: {thread_id}\n")
#         else:
#             try:
#                 # Если записи нет, создаем новый thread
#                 thread = await self.get_client().beta.threads.create()
#                 thread_id = thread.id
#                 logging.info(f"Создан новый thread: {thread_id}\n")

#                 # SQL-запрос для вставки или обновления thread_id в таблице bot_users
#                 sql_query = '''
#                 INSERT INTO bot_users (bot_id, user_id, thread_id, created_at, updated_at)
#                 VALUES ($1, $2, $3, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
#                 ON CONFLICT (bot_id, user_id)
#                 DO UPDATE SET thread_id = EXCLUDED.thread_id,
#                             updated_at = CURRENT_TIMESTAMP;
#                 '''
#                 await self.db_conn.execute_query(sql_query, (bot_id, user_id, thread_id))
#             except Exception as e:
#                 logging.error(f"Ошибка при создании thread через API: {e}")
#                 raise RuntimeError(f"Ошибка создания thread: {e}")
            
#         # Обновляем кеш thread_id
#         async with self.thread_lock:
#             self.user_threads[user_id] = thread_id
#         return thread_id

#     async def send_assistant_message(self, thread_id: str, content: str) -> None:
#         try:
#             await self.get_client().beta.threads.messages.create(
#                 thread_id,
#                 role="user",
#                 content=content
#             )
#         except Exception as e:
#             logging.error(f"Ошибка при отправке сообщения: {e}")
#             raise

#     async def start_assistant_run(self, thread_id: str) -> str:
#         try:
#             run = await self.get_client().beta.threads.runs.create(
#                 thread_id,
#                 assistant_id=self.assistant_id,
#                 instructions=self.instructions,
#                 tools=self.tools
#             )
#             return run.id
#         except Exception as e:
#             logging.error(f"Ошибка при запуске ассистента: {e}")
#             raise

#     async def retrieve_run_status(self, thread_id: str, run_id: str) -> dict:
#         try:
#             run_data = await self.get_client().beta.threads.runs.retrieve(
#                 thread_id=thread_id,
#                 run_id=run_id
#             )
#             return run_data
#         except Exception as e:
#             logging.error(f"Ошибка при получении статуса запуска: {e}")
#             raise
        
#     async def submit_tool_outputs(self, thread_id: str, run_id: str, tools_output: list) -> None:
#         try:
#             await self.get_client().beta.threads.runs.submit_tool_outputs(
#                 thread_id=thread_id,
#                 run_id=run_id,
#                 tool_outputs=tools_output
#             )
#         except Exception as e:
#             logging.error(f"Ошибка при отправке результатов инструментов: {e}")
#             raise