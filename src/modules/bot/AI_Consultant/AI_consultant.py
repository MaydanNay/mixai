import asyncio
import json
import time
import uuid
import logging
from dataclasses import dataclass, field
from collections import deque

from agents import Agent, ModelSettings, RunContextWrapper, Runner, function_tool, trace

from src.database.db_queries_bot import bot_db
from src.modules.bot.json.tools_config import Tools
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.bot.services.openai_synchronizer import OpenAIConnector
from src.modules.bot.AI_Consultant.run_instructions import LAUNCH_INSTRUCTIONS
from src.modules.connections.instagram.send_message_instagram import send_message_user
from src.modules.bot.services.assistant_response_handler import assistant_response_handler

# Реализация MemoryContext для хранения истории сообщений
@dataclass
class MemoryContext:
    bot_id: str
    customer_id: str
    messages: deque = field(default_factory=lambda: deque(maxlen=100))

    async def get_memory(self) -> list[dict]:
        """Получает историю диалога с пользователем"""
        memory = await bot_db.get_bot_customer_messages(self.customer_id)

        logging.info(f"История диалога {self.customer_id}: {memory}")
        return memory or []
    
    async def save_memory(self, user_message, assistant_messages) -> None:
        """Сохраняет сообщение пользователя и ответ ассистента в базу данных"""
        user_record = {"role": "user", "content": user_message}
        assistant_records = {"role": "assistant", "content": assistant_messages}

        # Сохраняем в кэш
        self.messages.append(user_record)
        self.messages.append(assistant_records)

        # Отправляем запрос на сохранение данных в базу данных
        await bot_db.insert_bot_customer_messages(
            customer_id=self.customer_id, 
            customer_message=user_record, 
            assistant_response=assistant_records
        )

class AI_consultant(OpenAIConnector):
    def __init__(self, bot_id: str, access_token: str, customer_id: str, crm: str) -> None:
        self.bot_id = bot_id
        self.customer_id = customer_id
        self.access_token = access_token
        self.tools_instance = Tools(bot_id, access_token, customer_id, crm)
        tools = self.tools_instance.tools
        self.instructions = LAUNCH_INSTRUCTIONS

        # Создаем объект памяти для агента с учетом bot_id и customer_id
        self.memory = MemoryContext(bot_id=self.bot_id, customer_id=self.customer_id)
        self.thread_ids = {}
        
    async def AIConsultant(self, user_message: str) -> str:
        agent = Agent[MemoryContext](
            name="AI-консультант",
            instructions= f"""
                Перед ответом на сообщение пользователя проанализируй историю диалога
                Избегай повторений
                Если диалог пуст, значит пока у вас диалога с пользователем не было
            """,
            model="gpt-4o-mini",
        )
        # Генерируем или получаем thread_id
        thread_id = self.thread_ids.get(self.customer_id) or str(uuid.uuid4())
        self.thread_ids[self.customer_id] = thread_id

        # Получаем историю из базы данных
        history: list[dict] = await self.memory.get_memory()  

        # Преобразуем историю в список сообщений
        messages = []
        for record in history:
            try:
                customer_msg = json.loads(record['customer_message'])
                assistant_msg = json.loads(record['assistant_response'])
            except json.JSONDecodeError as e:
                logging.error(f"Ошибка парсинга JSON: {e}")
                continue
            messages.append(customer_msg)
            messages.append(assistant_msg)

        # Добавляем историю диалога и новое сообщение пользователя
        input_messages = messages + [{"role": "user", "content": user_message}]

        # Ограничиваем историю
        MAX_MESSAGES = 20
        if len(input_messages) > MAX_MESSAGES:
            input_messages = input_messages[-MAX_MESSAGES:]

        # Запускаем агента с заданными входными данными
        result = await Runner.run(agent, input=input_messages)

        # Сохраняем историю диалога
        await self.memory.save_memory(user_message, result.final_output)
        return result.final_output


    async def dispatch_user_message(self, content: str, timeout: int = 60) -> str:
        """Отправляет сообщение пользователю"""
        start_time_post = time.time()

        assistant_response: str = await asyncio.wait_for(self.AIConsultant(user_message=content), timeout=timeout)
        logging.info(assistant_response)
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        assistant_messages = assistant_response_handler.process_and_split_block_response(
            assistant_response, max_length=999
        )
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        MAX_RETRIES = 3
        for assistant_message in assistant_messages:
            retries = 0
            while retries < MAX_RETRIES:
                try:
                    image_request = process_user_message(assistant_message["text_response"])
                    if not isinstance(assistant_message["text_response"], str):
                        logging.error(f"Некорректный формат ответа: {assistant_message}")
                        raise ValueError("Ответ ассистента должен быть строкой")
                    
                    await send_message_user(
                        self.access_token, self.customer_id, 
                        assistant_message["text_response"], 
                        assistant_message.get("image_response") or image_request
                    )
                    logging.info(f"Отправка сообщения пользователю {self.customer_id}: {assistant_message}\n")
                    break
                except Exception as e:
                    retries += 1
                    logging.warning(f"Попытка {retries} для {self.customer_id}: {e}")
                    if retries == MAX_RETRIES:
                        logging.error(f"Не удалось отправить сообщение после {MAX_RETRIES} попыток: {e}")
                        raise
                    await asyncio.sleep(1)
        end_time_post = time.time()
        logging.info(f"Время отправки всех сообщений пользователю: {end_time_post - start_time_post:.2f} секунд")

        return assistant_response




    # assistant_response: str = await self.run_assistant(content, timeout)



    # async def run_assistant(self, content: str, timeout: int = 60) -> str:
    #     """
    #     Запуск AI-консультанта
    #     """
    #     # Создаем или получаем thread_id
    #     thread_id = await self.get_or_create_thread(self.bot_id, self.user_id)
        
    #     # Отправляем сообщение только один раз
    #     await self.send_assistant_message(thread_id, content)
        
    #     # Максимальное число попыток
    #     max_attempts = 5

    #     # Запускаем ассистента
    #     for attempt in range(max_attempts):
    #         run_id = await self.start_assistant_run(thread_id)
    #         start_time = time.time()
    #         while time.time() - start_time < timeout:
    #             await asyncio.sleep(1)
    #             try:
    #                 run_data = await self.retrieve_run_status(thread_id, run_id)
    #             except Exception as e:
    #                 logging.error(f"Ошибка получения статуса запуска: {e}. Повтор запроса...")
    #                 continue

    #             if run_data.status == "completed":
    #                 messages_page = await self.client.beta.threads.messages.list(thread_id=thread_id)
    #                 assistant_response = None
    #                 for msg in messages_page.data:
    #                     if msg.role == "assistant":
    #                         assistant_response = msg.content[0].text.value
    #                         logging.info(f"AI-консультант: {assistant_response}")
    #                         break
    #                 if assistant_response is None:
    #                     raise RuntimeError("Ошибка при получении ответа ассистента.")
    #                 return assistant_response

    #             elif run_data.status == "requires_action":
    #                 requires_action = run_data.required_action.submit_tool_outputs.model_dump()
    #                 tool_actions = requires_action["tool_calls"]
    #                 tools_output = await self.tools_instance.process_tool_actions(tool_actions)
    #                 await self.submit_tool_outputs(thread_id, run_id, tools_output)

    #             elif run_data.status in ["failed", "cancelled", "expired"]:
    #                 logging.error(f"Запуск завершился со статусом: {run_data.status}. Отменяем run и пробуем снова.")
    #                 await self.cancel_active_run(thread_id)
    #                 break

    #             else:
    #                 logging.info("Ожидание завершения запуска ассистента...")
            
    #         # Если внутренний цикл завершился без получения ответа, происходит повторный запуск
    #         logging.info(f"Попытка {attempt + 1} завершилась неудачно. Повторный запуск...")
        
    #     raise RuntimeError("Превышено число попыток запуска ассистента или истек таймаут ожидания.")