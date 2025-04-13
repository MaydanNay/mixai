import json
import logging
import random

from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection
from src.modules.connections.instagram.send_message_instagram import send_message_user

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.crm.pasiflora.tools.order_data_collection import tool_order_data_collection

class Tools:
    def __init__(self, bot_id: str, access_token: str, user_id: str, crm: str):
        self.bot_id = bot_id
        self.access_token = access_token
        self.user_id = user_id

        self.tools = {}
        if crm == "pasiflora":
            self.tools = tool_get_items + tool_get_showcase + tool_get_specifications + tool_order_data_collection
        elif crm == "poster":
            logging.info("Poster еще не реализован")
        else:
            logging.warning("CRM не задан или неизвестен")


    # Обработка действий инструментов
    async def process_tool_actions(self, tool_actions: list) -> list:
        tools_output: list = []
        for action in tool_actions:
            func_name: str = action['function']['name']
            arguments = json.loads(action['function']['arguments'])
            output = None

            logging.info(f"Запуск функции {func_name}")

            # if func_name == "get_showcase":
            #     random_messages = [
            #         "Сейчас, пару минут, проверю витрину",
            #         "Одну минуту, проверю витрину",
            #         "Одну минуточку, проверю витрину", 
            #         "Сейчас проверю, проверю витрину", 
            #         "Минуточку, уточню информацию, проверю витрину", 
            #         "Один момент, проверю витрину", 
            #         "Пожалуйста, подождите немного, я сейчас проверю витрину", 
            #         "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
            #         "Пару минут, я проверю витрину, скоро отвечу", 
            #         "Один момент, быстро проверю витрину", 
            #     ]
                
            #     # Отправляем случайное сообщение пользователю
            #     random_message = random.choice(random_messages)
            #     await send_message_user(self.access_token, self.user_id, random_message, None)

            #     output = await cache_pasiflora.get_showcase()
            #     if isinstance(output, set):
            #         output_data = {"error": list(output)}
            #     else:
            #         output_data = output

            #     # Сохраняем bouquet_id для последующего использования (если он есть в output)
            #     if "bouquet_id" in output_data:
            #         self.cached_showcase = output_data  # или self.cached_showcase = output_data["bouquet_id"]
                
            #     tools_output.append({
            #         'tool_call_id': action['id'],
            #         'output': json.dumps(output_data)
            #     })

            if func_name == "get_showcase":
                random_messages = [
                    "Сейчас, пару минут, проверю витрину",
                    "Одну минуту, проверю витрину",
                    "Одну минуточку, проверю витрину", 
                    "Сейчас проверю, проверю витрину", 
                    "Минуточку, уточню информацию, проверю витрину", 
                    "Один момент, проверю витрину", 
                    "Пожалуйста, подождите немного, я сейчас проверю витрину", 
                    "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
                    "Пару минут, я проверю витрину, скоро отвечу", 
                    "Один момент, быстро проверю витрину", 
                ]
                
                random_message = random.choice(random_messages)
                await send_message_user(self.access_token, self.user_id, random_message, None)

                output = await cache_pasiflora.get_showcase()
                if isinstance(output, set):
                    output_data = {"error": list(output)}
                else:
                    output_data = output

                # Сохраняем данные из output_data для дальнейшего использования
                if "bouquet_id" in output_data:
                    # Если нужно сохранить только bouquet_id:
                    # self.cached_showcase = output_data["bouquet_id"]
                    # Если нужно сохранить всю информацию:
                    self.cached_showcase = output_data
                    logging.info(f"{self.cached_showcase}")
                
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output_data)
                })

            elif func_name == "get_specifications":
                random_messages = [
                    "Сейчас, пару минут, проверю какие букеты есть",
                    "Одну минуту, проверю какие букеты есть",
                    "Одну минуточку, проверю какие букеты есть", 
                    "Сейчас проверю, проверю какие букеты есть", 
                    "Минуточку, уточню информацию, проверю какие букеты есть", 
                    "Один момент, проверю какие букеты есть", 
                    "Пожалуйста, подождите немного, я сейчас проверю какие букеты есть", 
                    "Дайте мне пару минут, я уточню какие букеты есть на витрине", 
                    "Пару минут, я проверю какие букеты есть, скоро отвечу", 
                    "Один момент, быстро проверю какие букеты есть", 
                ]

                # Отправляем случайное сообщение пользователю
                random_message = random.choice(random_messages)
                await send_message_user(self.access_token, self.user_id, random_message, None)

                output = await cache_pasiflora.get_specifications()
                if isinstance(output, set):
                    output_data = {"error": list(output)}
                else:
                    output_data = output

                # Сохраняем bouquet_id для последующего использования (если он есть в output)
                if "bouquet_id" in output_data:
                    self.cached_showcase = output_data  # или self.cached_showcase = output_data["bouquet_id"]
                
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output_data)
                })

            elif func_name == "get_items":
                random_messages = [
                    "Сейчас, пару минут, проверю какие товары есть",
                    "Одну минуту, проверю какие товары есть",
                    "Одну минуточку, проверю какие товары есть", 
                    "Сейчас проверю, проверю какие товары есть", 
                    "Минуточку, уточню информацию, проверю какие товары есть", 
                    "Один момент, проверю какие товары есть", 
                    "Пожалуйста, подождите немного, я сейчас проверю какие товары есть", 
                    "Дайте мне пару минут, я уточню какие товары есть на витрине", 
                    "Пару минут, я проверю какие товары есть, скоро отвечу", 
                    "Один момент, быстро проверю какие товары есть", 
                ]
                
                # Отправляем случайное сообщение пользователю
                random_message = random.choice(random_messages)
                await send_message_user(self.access_token, self.user_id, random_message, None)

                output = await cache_pasiflora.get_items(category=arguments["category"])
                if isinstance(output, set):
                    output_data = {"error": list(output)}
                else:
                    output_data = output
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output_data)
                })

            elif func_name == "order_data_collection":
                random_messages = [
                    "Сейчас, пару минут, оформлю заказ",
                    "Одну минуту, оформлю заказ",
                    "Одну минуточку, оформлю заказ", 
                    "Сейчас проверю, оформлю заказ", 
                    "Минуточку, уточню информацию, оформлю заказ", 
                    "Один момент, оформлю заказ", 
                    "Пожалуйста, подождите немного, я сейчас оформлю заказ", 
                    "Дайте мне пару минут, я оформлю заказ", 
                    "Пару минут, я оформлю заказ, скоро отвечу", 
                    "Один момент, быстро оформлю заказ", 
                ]
                
                # Отправляем случайное сообщение пользователю
                random_message = random.choice(random_messages)
                await send_message_user(self.access_token, self.user_id, random_message, None)
                
                # Получаем bouquet_id из ранее сохранённых данных
                bouquet_id = arguments.get("bouquet_id")
                if not bouquet_id and hasattr(self, "cached_showcase") and "bouquet_id" in self.cached_showcase:
                    bouquet_id = self.cached_showcase["bouquet_id"]
                logging.info(f"bouquet_id {bouquet_id}")
                output = await order_data_collection(
                    self.bot_id,
                    bouquet_id=bouquet_id,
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
                    customer_name=arguments["customer_name"],
                    customer_phone=arguments["customer_phone"],
                    customer_gender=arguments["customer_gender"],
                    customer_instagram=arguments["customer_instagram"]
                )
                if isinstance(output, set):
                    output_data = {"error": list(output)}
                else:
                    output_data = output
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output_data)
                })

            else:
                logging.warning(f"Неизвестный инструмент: {func_name}")
                output = {"error": f"Неизвестный инструмент: {func_name}"}
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output)
                })

            logging.info(f"Ответ от функции {func_name}: {json.dumps(output, indent=4, ensure_ascii=False)}")
            logging.info(f"Функция {func_name} завершила выполнение\n")
            
        return tools_output