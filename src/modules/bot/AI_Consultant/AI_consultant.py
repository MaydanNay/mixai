import os
import json
import time
import random
import asyncio
import logging

from src.database.db_queries_bot import bot_db
from src.modules.bot.json.tools_config import Tools
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.bot.services.openai_synchronizer import OpenAIConnector
from src.modules.bot.AI_Consultant.run_instructions import LAUNCH_INSTRUCTIONS
from src.modules.connections.instagram.send_message_instagram import send_message_user
from src.modules.bot.services.assistant_response_handler import assistant_response_handler
from src.modules.bot.agents.agent import AIConsultant

class AI_consultant(OpenAIConnector):
    def __init__(self, bot_id: str, access_token: str, user_id: str, crm: str) -> None:
        self.bot_id = bot_id
        self.user_id = user_id
        self.access_token = access_token
        self.tools_instance = Tools(bot_id, access_token, user_id, crm)
        tools = self.tools_instance.tools

        instructions = LAUNCH_INSTRUCTIONS
        assistant_id: str = os.getenv('AI_Consultant')
        super().__init__(assistant_id, instructions, tools)

    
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


    async def dispatch_user_message(self, content: str, timeout: int = 60) -> str:
        """
        Отправляем сообщение пользователю и сохраняем историю в БД
        """
        start_time_post = time.time()
        # assistant_response: str = await self.run_assistant(content, timeout)

        AI_consultant = AIConsultant(user_message = content)
        assistant_response: str = await AI_consultant.language_agent()
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        assistant_messages = assistant_response_handler.process_and_split_block_response(assistant_response, max_length=999)
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        for assistant_message in assistant_messages:
            try:
                image_request = process_user_message(assistant_message["text_response"])
                if image_request:
                    logging.info(f"Пользователь запросил изображение: {image_request}")

                # Отправляем сообщение пользователю
                await send_message_user(self.access_token, self.user_id, assistant_message["text_response"], assistant_message.get("image_response") or image_request)
                
                logging.info(f"Отправка сообщения пользователю {self.user_id}: {assistant_message}\n")
            except Exception as e:
                logging.exception(f"Ошибка при отправке сообщения пользователю {self.user_id}: {e}")

        end_time_post = time.time()
        logging.info(f"Время отправки всех сообщений пользователю: {end_time_post - start_time_post:.2f} секунд")
        
        await bot_db.insert_bot_customer_messages(customer_id=self.user_id, customer_message=content, assistant_response=assistant_messages)
        return assistant_response