import os
import json
import time
import uuid
import random
import asyncio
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

    def add_message(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})

    def get_memory(self) -> list:
        return list(self.messages)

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
        
    # async def AIConsultant(self, user_message) -> str:
    #     agent = Agent[MemoryContext](
    #         name="AI-консультант",
    #         instructions=self.instructions,
    #         model="gpt-4o-mini"
    #     )

    #     # Получаем всю историю сообщений из памяти
    #     memory_context = self.memory.get_memory()

    #     # Выбирает последние 20 сообщений
    #     recent_window = 20
    #     if len(memory_context) > recent_window:
    #         history_to_pass = memory_context[-recent_window:]
    #     else:
    #         history_to_pass = memory_context

    #     # Запускаем агента с выбранной историей диалога
    #     result = await Runner.run(agent, history_to_pass + user_message)

    #     # Получаем новые сообщения из результата (ответы агента и т.д.)
    #     new_messages = result.to_input_list()

    #     # Обновляем память: добавляем все новые сообщения
    #     for msg in new_messages:
    #         self.memory.add_message(msg.get("role", "unknown"), msg.get("content", ""))

    #     logging.info(json.dumps(self.memory.get_memory(), indent=4, ensure_ascii=False, default=str))
    #     return result.final_output
        
    async def AIConsultant(self, user_message: str) -> str:
        agent = Agent[MemoryContext](
            name="AI-консультант",
            instructions=self.instructions,
            model="gpt-4o-mini"
        )

        # Получаем всю историю сообщений из памяти
        memory_context = self.memory.get_memory()

        # Выбираем последние 20 сообщений
        recent_window = 20
        if len(memory_context) > recent_window:
            history_to_pass = memory_context[-recent_window:]
        else:
            history_to_pass = memory_context

        # Генерируем уникальный идентификатор для группы диалога
        thread_id = str(uuid.uuid4())
        
        # Формируем входные данные: объединяем историю с новым сообщением,
        input_messages = history_to_pass + [{"role": "user", "content": user_message}]

        logging.info(user_message)

        with trace(workflow_name="Conversation", group_id=thread_id):
            # Запускаем агента с заданными входными данными
            result = await Runner.run(agent, input_messages)

            # Получаем новые сообщения из результата (ответы агента и т.д.)
            new_messages = result.to_input_list()

            # Обновляем память: добавляем новые сообщения в контекст
            for msg in new_messages:
                self.memory.add_message(msg.get("role", "unknown"), msg.get("content", ""))

            logging.info(json.dumps(self.memory.get_memory(), indent=4, ensure_ascii=False, default=str))
            return result.final_output

    async def dispatch_user_message(self, content: str, timeout: int = 60) -> str:
        """
        Отправляем сообщение пользователю и сохраняем историю в БД
        """
        start_time_post = time.time()

        assistant_response: str = await self.AIConsultant(user_message=content)
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        assistant_messages = assistant_response_handler.process_and_split_block_response(
            assistant_response, max_length=999
        )
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        for assistant_message in assistant_messages:
            try:
                image_request = process_user_message(assistant_message["text_response"])
                if image_request:
                    logging.info(f"Пользователь запросил изображение: {image_request}")

                await send_message_user(
                    self.access_token, self.customer_id, 
                    assistant_message["text_response"], 
                    assistant_message.get("image_response") or image_request
                )
                logging.info(f"Отправка сообщения пользователю {self.customer_id}: {assistant_message}\n")
            except Exception as e:
                logging.exception(f"Ошибка при отправке сообщения пользователю {self.customer_id}: {e}")

        end_time_post = time.time()
        logging.info(f"Время отправки всех сообщений пользователю: {end_time_post - start_time_post:.2f} секунд")
        
        await bot_db.insert_bot_customer_messages(
            customer_id=self.customer_id, 
            customer_message=content, 
            assistant_response=assistant_messages
        )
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