# import json
# import random
# import logging
# from agents import Tool
# from agents.mcp.server import MCPServer, CallToolResult

# from src.modules.bot.AI_Consultant.search_bouquet import get_bouquet_by_name
# from src.modules.bot.AI_Consultant.order_data_collection import order_data_collection
# from src.modules.connections.instagram.send_message_instagram import send_message_user
# from src.modules.connections.crm.pasiflora.tools.order_data_collection import tool_order_data_collection

# class ToolsMCPServer(MCPServer):
#     def __init__(self, name: str, bot_id: str, access_token: str, customer_id: str):
#         self._name = name
#         self._cached_tools = None

#         self.bot_id = bot_id
#         self.access_token = access_token
#         self.customer_id = customer_id
    
#     async def list_tools(self):
#         """
#         Возвращает список доступных инструментов с кэшированием
#         """
#         if self._cached_tools is None:
#             self._cached_tools = [
#                 Tool(
#                     name=spec["name"],
#                     description=spec["description"],
#                     parameters=spec["parameters"]
#                 ) for spec in tool_order_data_collection
#             ]
#         return self._cached_tools
    
#     async def call_tool(self, tool_name: str, parameters: dict):
#         """
#         Выполняет вызов инструмента
#         """
#         logging.info(f"Вызов инструмента: {tool_name} с параметрами: {parameters}")
#         try:
#             if tool_name == "order_data_collection":
#                 random_message = random.choice([
#                     "Сейчас, пару минут, оформлю заказ",
#                     "Одну минуту, оформлю заказ",
#                     "Одну минуточку, оформлю заказ", 
#                     "Сейчас проверю, оформлю заказ", 
#                     "Минуточку, уточню информацию, оформлю заказ", 
#                     "Один момент, оформлю заказ", 
#                     "Пожалуйста, подождите немного, я сейчас оформлю заказ", 
#                     "Дайте мне пару минут, я оформлю заказ", 
#                     "Пару минут, я оформлю заказ, скоро отвечу", 
#                     "Один момент, быстро оформлю заказ", 
#                 ])
#                 await send_message_user(self.access_token, self.customer_id, random_message, None)

#                 bouquet_name = parameters.get("bouquet_name", "").strip()
#                 bouquet_result = await get_bouquet_by_name(bouquet_name)
#                 if "error" in bouquet_result:
#                     return CallToolResult(error=bouquet_result["error"])

#                 bouquet_id = bouquet_result["bouquet_id"]
#                 bouquet_name = bouquet_result["bouquet_name"]
#                 bouquet_type = bouquet_result["bouquet_type"]

#                 # required_params = ["bouquet_name", "bouquet_quantity", "bouquet_price"]
#                 # for param in required_params:
#                 #     if param not in parameters:
#                 #         return CallToolResult(error=f"Отсутствует обязательный параметр '{param}'")
                    
#                 output = await order_data_collection(
#                     self.bot_id,
#                     bouquet_id=bouquet_id,
#                     bouquet_name=bouquet_name,
#                     bouquet_type=bouquet_type,
#                     bouquet_quantity=parameters.get("bouquet_quantity"),
#                     bouquet_price=parameters.get("bouquet_price"),
#                     variant_bouquet_title=parameters.get("variant_bouquet_title"),
#                     variant_bouquet_data=parameters.get("variant_bouquet_data"),
#                     additional_product_name=parameters.get("additional_product_name"),
#                     additional_product_quantity=parameters.get("additional_product_quantity"),
#                     additional_product_price=parameters.get("additional_product_price"),
#                     description_order=parameters.get("description_order"),
#                     delivery=parameters.get("delivery"),
#                     delivery_address=parameters.get("delivery_address", ""),
#                     delivery_street=parameters.get("delivery_street", ""),
#                     delivery_house=parameters.get("delivery_house", ""),
#                     delivery_building=parameters.get("delivery_building", ""),
#                     delivery_apartment=parameters.get("delivery_apartment", ""),
#                     delivery_comments=parameters.get("delivery_comments", ""),
#                     delivery_contact=parameters.get("delivery_contact", ""),
#                     delivery_phone=parameters.get("delivery_phone", ""),
#                     delivery_datetime=parameters.get("delivery_datetime"),
#                     total_cost=parameters.get("total_cost"),
#                     customer_name=parameters.get("customer_name"),
#                     customer_phone=parameters.get("customer_phone"),
#                     customer_gender=parameters.get("customer_gender"),
#                     customer_instagram=parameters.get("customer_instagram")
#                 )
#                 return CallToolResult(result=output)

#             else:
#                 return CallToolResult(error=f"Неизвестный инструмент: {tool_name}")
#         except Exception as e:
#             return CallToolResult(error=f"Ошибка при вызове инструмента: {str(e)}")