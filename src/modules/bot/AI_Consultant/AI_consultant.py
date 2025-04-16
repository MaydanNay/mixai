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

# Другие импорты, как в исходном файле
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
    def __init__(self, bot_id: str, access_token: str, user_id: str, crm: str) -> None:
        self.bot_id = bot_id
        self.user_id = user_id
        self.access_token = access_token
        self.tools_instance = Tools(bot_id, access_token, user_id, crm)
        tools = self.tools_instance.tools

        self.instructions = LAUNCH_INSTRUCTIONS

        # Идентификатор беседы и история сообщений для поддержания контекста
        self.conversation_id = str(uuid.uuid4())
        self.conversation_history = []  # используется для передачи истории в Runner.run()
        
        # Создаем объект памяти для агента с учетом bot_id и user_id (customer_id)
        self.memory = MemoryContext(bot_id=self.bot_id, customer_id=self.user_id)
        
        # Значение входящего сообщения, которое будет обновляться при каждом вызове
        self.user_message = None

    async def AIConsultant(self, user_message) -> str:
        agent = Agent[MemoryContext](
            name="AI-консультант",
            instructions=self.instructions,
            model="gpt-4.1-nano"
        )

        # Сохраняем новое сообщение пользователя в память
        self.memory.add_message("user", user_message)

        # Добавляем его в историю беседы, которая используется для передачи контекста в агента
        self.conversation_history.append({"role": "user", "content": user_message})

        # Определяем окно последних сообщений (например, последние 20 сообщений)
        recent_window = 10
        if len(self.conversation_history) > recent_window:
            history_to_pass = self.conversation_history[-recent_window:]
        else:
            history_to_pass = self.conversation_history

        # (Опционально) можно добавить системное сообщение, которое акцентирует внимание на новых сообщениях
        # Например:
        # history_to_pass.append({
        #     "role": "system",
        #     "content": "Обрабатывай последние пользовательские сообщения для актуального контекста."
        # })

        with trace(workflow_name="Conversation", group_id=self.conversation_id):
            # Передаем выбранное окно сообщений для сохранения контекста
            result = await Runner.run(agent, history_to_pass)

            # Получаем список новых сообщений из результата (ответы агента и т.п.)
            new_messages = result.to_input_list()

            # Обновляем общую историю и память: сохраняем все новые сообщения
            self.conversation_history.extend(new_messages)
            for msg in new_messages:
                self.memory.add_message(msg.get("role", "unknown"), msg.get("content", ""))
            
            logging.info(json.dumps(self.conversation_history, indent=4, ensure_ascii=False, default=str))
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
                    self.access_token, self.user_id, 
                    assistant_message["text_response"], 
                    assistant_message.get("image_response") or image_request
                )
                logging.info(f"Отправка сообщения пользователю {self.user_id}: {assistant_message}\n")
            except Exception as e:
                logging.exception(f"Ошибка при отправке сообщения пользователю {self.user_id}: {e}")

        end_time_post = time.time()
        logging.info(f"Время отправки всех сообщений пользователю: {end_time_post - start_time_post:.2f} секунд")
        
        await bot_db.insert_bot_customer_messages(
            customer_id=self.user_id, 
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