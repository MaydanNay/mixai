import os
import json
import time
import random
import asyncio
import logging

from src.database.db_queries_bot import bot_db
# from src.modules.sendpulse.sendpulse_api import sendpulse
from src.modules.bot.AI_Consultant.tools import tools_list
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.bot.services.openai_synchronizer import OpenAIConnector
from src.modules.bot.AI_Consultant.instructions import data_instructions
from src.modules.bot.AI_Consultant.process_order import order_data_collection
from src.modules.bot.services.assistant_response_handler import assistant_response_handler
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.database.db_cache import cache_pasiflora

from src.modules.auth.controllers.instagram.send_message_instagram import send_message_user

class AI_consultant(OpenAIConnector):
    def __init__(self, instructions: str = None, tools: list = None) -> None:
        instructions = str(data_instructions)
        assistant_id: str = os.getenv('AI_Consultant')
        super().__init__(assistant_id, instructions, tools or tools_list)

    async def process_tool_actions(self, tool_actions: list) -> list:
        """
        Обработка действий инструментов. 
        """
        tools_output: list = []
        for action in tool_actions:
            func_name: str = action['function']['name']
            arguments = json.loads(action['function']['arguments'])
            logging.info(f"Запуск функции {func_name}")

            if func_name == "get_bouquets_showcase":
                output = await cache_pasiflora.get_bouquet_cache()
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output)
                })
                logging.info(f"Ответ от функции: {json.dumps(output, indent=4, ensure_ascii=False)}")

            elif func_name == "get_bouquets_recipes":
                output = await cache_pasiflora.get_spec_cache()
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output)
                })
                logging.info(f"Ответ от функции: {json.dumps(output, indent=4, ensure_ascii=False)}")

            elif func_name == "get_items_catalog":
                output = await cache_pasiflora.get_items_catalog(category=arguments["category"])
                if isinstance(output, set):
                    tools_output.append({
                        'tool_call_id': action['id'],
                        'output': json.dumps({"error": list(output)})
                    })
                else:
                    tools_output.append({
                        'tool_call_id': action['id'],
                        'output': json.dumps(output)
                    })
                logging.info(f"Ответ от функции: {json.dumps(output, indent=4, ensure_ascii=False)}")

            elif func_name == "order_data_collection":
                output = await order_data_collection(
                    bouquet_name=arguments["bouquet_name"],
                    bouquet_quantity=arguments["bouquet_quantity"],
                    bouquet_price=arguments["bouquet_price"],
                    variant_bouquet_title=arguments["variant_bouquet_title"],
                    variant_bouquet_data=arguments["variant_bouquet_data"],
                    additional_product_name=arguments["additional_product_name"],
                    additional_product_quantity=arguments["additional_product_quantity"],
                    additional_product_price=arguments["additional_product_price"],
                    description_order=arguments["description_order"],
                    delivery=arguments["delivery"],
                    delivery_address=arguments.get("delivery_address", ""),
                    delivery_street=arguments.get("delivery_street", ""),
                    delivery_house=arguments.get("delivery_house", ""),
                    delivery_building=arguments.get("delivery_building", ""),
                    delivery_apartment=arguments.get("delivery_apartment", ""),
                    delivery_comments=arguments.get("delivery_comments", ""),
                    delivery_contact=arguments.get("delivery_contact", ""),
                    delivery_phone=arguments.get("delivery_phone", ""),
                    delivery_datetime=arguments["delivery_datetime"],
                    total_cost=arguments["total_cost"],
                    user_name=arguments["user_name"],
                    user_phone=arguments["user_phone"],
                    user_instagram=arguments["user_instagram"],
                    user_gender=arguments["user_gender"],
                )
                logging.info(f"Ответ от функции: {json.dumps(output, indent=4, ensure_ascii=False)}")
                if isinstance(output, set):
                    tools_output.append({
                        'tool_call_id': action['id'],
                        'output': json.dumps({"error": list(output)})
                    })
                else:
                    tools_output.append({
                        'tool_call_id': action['id'],
                        'output': json.dumps(output)
                    })
            else:
                logging.warning(f"Неизвестный инструмент: {func_name}")
            logging.info(f"Функция {func_name} завершила выполнение\n")
        return tools_output

    async def run_assistant(self, bot_id: str, user_id: str, content: str, timeout: int = 60) -> str:
        """
        Запуск AI-консультанта.
        """
        thread_id: str = await self.get_or_create_thread(bot_id, user_id)
        await self.send_assistant_message(thread_id, content)
        run_id: str = await self.start_assistant_run(thread_id)
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            await asyncio.sleep(1)
            try:
                run_data: dict = await self.retrieve_run_status(thread_id, run_id)
            except Exception as e:
                logging.error(f"Ошибка получения статуса запуска: {e}. Повтор запроса...")
                await asyncio.sleep(1)
                continue
            
            if run_data.status == "completed":
                messages_page = await self.client.beta.threads.messages.list(thread_id=thread_id)
                assistant_response: str = None

                for msg in messages_page.data:
                    if msg.role == "assistant":
                        assistant_response = msg.content[0].text.value
                        logging.info(f"AI-консультант: {assistant_response}\n")
                        break
                if assistant_response is None:
                    raise RuntimeError("Ошибка при получении ответа ассистента.")
                return assistant_response

            elif run_data.status == "requires_action":
                random_messages = [
                    "Сейчас пару секунд", 
                    "Одну минуту", 
                    "Сейчас проверю", 
                    "Минуточку, уточняю информацию", 
                    "Секундочку, посмотрю данные", 
                    "Один момент, проверяю", 
                    "Пожалуйста, подождите немного", 
                    "Сейчас посмотрю и вернусь к вам", 
                    "Дайте мне пару секунд, чтобы уточнить", 
                    "Я проверяю, скоро отвечу", 
                    "Пару сек, проверяю детали", 
                    "Один момент, собираю информацию", 
                    "Сейчас, пару секунд, уточню детали"
                ]
                
                # Отправляем случайное сообщение пользователю
                random_message = random.choice(random_messages)
                # await asyncio.to_thread(sendpulse.send_message_user, user_id, random_message, None)
                await asyncio.to_thread(send_message_user, user_id, random_message, None)

                requires_action = run_data.required_action.submit_tool_outputs.model_dump()
                tool_actions = requires_action["tool_calls"]
                tools_output = await self.process_tool_actions(tool_actions)
                await self.submit_tool_outputs(thread_id, run_id, tools_output)
            
            elif run_data.status in ["failed", "cancelled", "expired"]:
                raise RuntimeError(f"Запуск завершился со статусом: {run_data.status}")
            else:
                logging.info("Ожидание завершения запуска ассистента...")
        raise TimeoutError("Таймаут ожидания ответа ассистента.")

    async def dispatch_user_message(self, bot_id: str, user_id: str, content: str, timeout: int = 60) -> str:
        """
        Отправка сообщения пользователю и сохранение истории в БД.
        Теперь bot_id передаётся явно, что позволяет избежать конфликтов при работе нескольких ботов.
        """
        start_time_post = time.time()
        assistant_response: str = await self.run_assistant(bot_id, user_id, content, timeout)
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        end_time_post = time.time()
        logging.info(f"Время обработки assistant_response: {end_time_post - start_time_post:.2f} секунд\n")
        
        assistant_messages = assistant_response_handler.process_and_split_block_response(
            assistant_response,
            max_length=999,
        )
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        for assistant_message in assistant_messages:
            try:
                image_request = process_user_message(assistant_message["text_response"])
                if image_request:
                    logging.info(f"Пользователь запросил изображение: {image_request}")

                # await asyncio.to_thread(sendpulse.send_message_user, user_id, assistant_message["text_response"], assistant_message.get("image_response") or image_request)
                await asyncio.to_thread(send_message_user, user_id, assistant_message["text_response"], assistant_message.get("image_response") or image_request)
                
                logging.info(f"Отправка сообщения пользователю {user_id}: {assistant_message}\n")
            except Exception as e:
                logging.exception(f"Ошибка при отправке сообщения пользователю {user_id}: {e}")
        end_time_post = time.time()
        logging.info(f"Время отправки всех сообщений пользователю: {end_time_post - start_time_post:.2f} секунд")
        
        await bot_db.insert_bot_user_messages(user_id=user_id, user_message=content, response_assistant=assistant_messages)
        return assistant_response