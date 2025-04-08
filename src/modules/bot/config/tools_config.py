import json
import logging

from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection
from src.modules.connections.crm.pasiflora.database.db_cache import cache_pasiflora

from src.modules.connections.crm.pasiflora.tools.get_items import tool_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import tool_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import tool_get_specifications
from src.modules.connections.crm.pasiflora.tools.order_data_collection import tool_order_data_collection

class Tools:
    def __init__(self, crm: str):
        self.tools = {}
        if crm == "pasiflora":
            self.tools = {
                "get_items": tool_get_items,
                "get_showcase": tool_get_showcase,
                "get_specifications": tool_get_specifications,
                "order_data_collection": tool_order_data_collection
            }
        elif crm == "poster":
            logging.info("Poster еще не реализован")
        else:
            logging.warning("CRM не задан или неизвестен")


    async def process_tool_actions(self, tool_actions: list) -> list:
        """
        Обработка действий инструментов.
        """
        tools_output: list = []
        for action in tool_actions:
            func_name: str = action['function']['name']
            arguments = json.loads(action['function']['arguments'])
            output = None

            logging.info(f"Запуск функции {func_name}")

            if func_name == "get_showcase":
                output = await cache_pasiflora.get_showcase()
                if isinstance(output, set):
                    output_data = {"error": list(output)}
                else:
                    output_data = output
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output_data)
                })

            elif func_name == "get_specifications":
                output = await cache_pasiflora.get_specifications()
                if isinstance(output, set):
                    output_data = {"error": list(output)}
                else:
                    output_data = output
                tools_output.append({
                    'tool_call_id': action['id'],
                    'output': json.dumps(output_data)
                })

            elif func_name == "get_items":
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



    # async def process_tool_actions(self, tool_actions: list) -> list:
    #     """
    #     Обработка действий инструментов. 
    #     """
    #     tools_output: list = []
    #     for action in tool_actions:
    #         func_name: str = action['function']['name']
    #         arguments = json.loads(action['function']['arguments'])
    #         logging.info(f"Запуск функции {func_name}")

    #         if func_name == "get_showcase":
    #             output = await cache_pasiflora.get_showcase()
    #             if isinstance(output, set):
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps({"error": list(output)})
    #                 })
    #             else:
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps(output)
    #                 })

    #         elif func_name == "get_specifications":
    #             output = await cache_pasiflora.get_specifications()
    #             if isinstance(output, set):
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps({"error": list(output)})
    #                 })
    #             else:
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps(output)
    #                 })

    #         elif func_name == "get_items":
    #             output = await cache_pasiflora.get_items(category=arguments["category"])
    #             if isinstance(output, set):
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps({"error": list(output)})
    #                 })
    #             else:
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps(output)
    #                 })

    #         elif func_name == "order_data_collection":
    #             output = await order_data_collection(
    #                 bouquet_name=arguments["bouquet_name"],
    #                 bouquet_quantity=arguments["bouquet_quantity"],
    #                 bouquet_price=arguments["bouquet_price"],
    #                 variant_bouquet_title=arguments["variant_bouquet_title"],
    #                 variant_bouquet_data=arguments["variant_bouquet_data"],
    #                 additional_product_name=arguments["additional_product_name"],
    #                 additional_product_quantity=arguments["additional_product_quantity"],
    #                 additional_product_price=arguments["additional_product_price"],
    #                 description_order=arguments["description_order"],
    #                 delivery=arguments["delivery"],
    #                 delivery_address=arguments.get("delivery_address", ""),
    #                 delivery_street=arguments.get("delivery_street", ""),
    #                 delivery_house=arguments.get("delivery_house", ""),
    #                 delivery_building=arguments.get("delivery_building", ""),
    #                 delivery_apartment=arguments.get("delivery_apartment", ""),
    #                 delivery_comments=arguments.get("delivery_comments", ""),
    #                 delivery_contact=arguments.get("delivery_contact", ""),
    #                 delivery_phone=arguments.get("delivery_phone", ""),
    #                 delivery_datetime=arguments["delivery_datetime"],
    #                 total_cost=arguments["total_cost"],
    #                 user_name=arguments["user_name"],
    #                 user_phone=arguments["user_phone"],
    #                 user_instagram=arguments["user_instagram"],
    #                 user_gender=arguments["user_gender"],
    #             )
    #             if isinstance(output, set):
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps({"error": list(output)})
    #                 })
    #             else:
    #                 tools_output.append({
    #                     'tool_call_id': action['id'],
    #                     'output': json.dumps(output)
    #                 })
    #         else:
    #             logging.warning(f"Неизвестный инструмент: {func_name}")

    #         logging.info(f"Ответ от функции: {json.dumps(output, indent=4, ensure_ascii=False)}")
    #         logging.info(f"Функция {func_name} завершила выполнение\n")
    #     return tools_output