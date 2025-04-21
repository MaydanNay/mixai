import logging
from agents import FunctionTool, function_tool

from src.modules.auth.telegram.telegram_bot import order_manager
from src.modules.bot.utils.phone_verification import phone_verification
from src.modules.bot.AI_Consultant.search_bouquet import get_bouquet_by_title
from src.modules.bot.AI_Consultant.process_order_data import process_order_data

async def order_data_collection(    
    bot_id: str,
    bouquet_title: str,
    bouquet_quantity: int,
    bouquet_price: float,
    variant_bouquet_title: str,
    variant_bouquet_data: dict,
    additional_product_name: str,
    additional_product_quantity: int,
    additional_product_price: float,
    description_order: str,
    delivery: bool,
    delivery_address: str,
    delivery_street: str,
    delivery_house: str,
    delivery_building: str,
    delivery_apartment: str,
    delivery_comments: str,
    delivery_contact: str,
    delivery_phone: str,
    delivery_datetime: str,
    total_cost: float,
    customer_name: str,
    customer_phone: str,
    customer_gender: str,
    customer_instagram: str,
) -> dict:
    """
    Инструмент для сбора и проверки данных заказа: получение информации о букете и вызов основного процесса оформления.
    """
    bouquet_info = await get_bouquet_by_title(bouquet_title=bouquet_title)
    logging.info(f"bouquet_info in tool: {bouquet_info}")
    if not bouquet_info or "bouquet_id" not in bouquet_info:
        return {"error": "Не удалось найти информацию о букете по заголовку"}
    bouquet_id = bouquet_info.get("bouquet_id")
    bouquet_title = bouquet_info.get("bouquet_title")
    bouquet_type = bouquet_info.get("bouquet_type")
    try:
        # Проверяем данные букета
        if not bouquet_id.strip():
            logging.error("Ошибка: bouquet_id пустое")
            return {"error": "bouquet_id не может быть пустым"}
        if not bouquet_title.strip():
            logging.error("Ошибка: Название букета пустое")
            return {"error": "Название букета не может быть пустым"}
        if bouquet_quantity <= 0:
            logging.error(f"Ошибка: Неверное количество букета: {bouquet_quantity}")
            return {"error": "Количество букета должно быть больше нуля"}
        if bouquet_price < 0:
            logging.error(f"Ошибка: Отрицательная стоимость букета: {bouquet_price}")
            return {"error": "Стоимость букета не может быть отрицательной"}

        # Проверяем данные дополнительного продукта и устанавливаем значения по умолчанию, если имя пустое
        if not additional_product_name.strip():
            add_name = ""
            add_qty = 0
            add_price = 0.0
        else:
            add_name = additional_product_name
            add_qty = additional_product_quantity
            add_price = additional_product_price
            if add_qty <= 0:
                logging.error(f"Ошибка: Неверное кол-во доп. продукта: {add_qty}")
                return {"error": "Количество дополнительного продукта должно быть больше нуля"}
            if add_price < 0:
                logging.error(f"Ошибка: Отрицательная стоимость доп. продукта: {add_price}")
                return {"error": "Стоимость дополнительного продукта не может быть отрицательной"}

        # Проверяем данные доставки
        if not isinstance(delivery, bool):
            logging.error(f"Ошибка: Тип доставки должен быть boolean, получено: {type(delivery)}")
            return {"error": "Тип доставки должен быть boolean"}
        if delivery:
            if not delivery_address.strip():
                logging.error("Ошибка: Адрес доставки пустой")
                return {"error": "Адрес доставки не должен быть пустым"}
        # Проверяем телефон получателя
        verified_delivery_phone = await phone_verification(delivery_phone)
        if isinstance(verified_delivery_phone, dict) and "error" in verified_delivery_phone:
            logging.error(f"Ошибка при проверке телефона получателя: {verified_delivery_phone['error']}")
            return verified_delivery_phone

        # Проверяем данные клиента
        if not customer_phone.strip():
            logging.error("Ошибка: customer_phone пустой")
            return {"error": "customer_phone не должен быть пустым"}
        verified_customer_phone = await phone_verification(customer_phone)
        if isinstance(verified_customer_phone, dict) and "error" in verified_customer_phone:
            logging.error(f"Ошибка при проверке телефона отправителя: {verified_customer_phone['error']}")
            return verified_customer_phone
        if not customer_name.strip():
            logging.error("Ошибка: customer_name пустое")
            return {"error": "customer_name не может быть пустым"}
        if not customer_gender.strip():
            logging.error("Ошибка: customer_gender пустой")
            return {"error": "customer_gender не может быть пустым"}

        # Формируем итоговый словарь заказа
        order_payload = {
            "bot_id": bot_id,
            "bouquet": {
                "id": bouquet_id,
                "name": bouquet_title,
                "type": bouquet_type,
                "quantity": bouquet_quantity,
                "price": bouquet_price,
                "variant_bouquet_title": variant_bouquet_title,
                "variant_bouquet_data": variant_bouquet_data,
            },
            "additional_product": {
                "name": add_name,
                "quantity": add_qty,
                "price": add_price
            },
            "description_order": description_order,
            "delivery": delivery,
            "delivery_details": {
                "address": delivery_address,
                "street": delivery_street,
                "house": delivery_house,
                "building": delivery_building,
                "apartment": delivery_apartment,
                "comments": delivery_comments,
                "contact": delivery_contact,
                "phone": verified_delivery_phone,
                "datetime": delivery_datetime
            },
            "total_cost": total_cost,
            "customer_name": customer_name,
            "customer_phone": verified_customer_phone,
            "customer_gender": customer_gender,
            "customer_instagram": customer_instagram,
        }
        # Сохраняем и ставим в очередь
        await process_order_data(bot_id, order_payload)
        logging.info(f"[COLLECTION] Заказ сформирован: {order_payload}")
        await order_manager.enqueue_order(bot_id, order_payload)

        return order_payload
    except Exception as e:
        logging.error(f"Неожиданная ошибка при сборе заказа: {e}")
        return {"error": "Внутренняя ошибка сервера"}


# Теперь создаём FunctionTool вручную:
order_data_tool = FunctionTool(
    name="order_data_collection",
    description="Сбор и проверка данных для оформления заказа пользователя",
    params_json_schema={
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "bot_id":                   {"type": "string"},
            "bouquet_title":            {"type": "string"},
            "bouquet_quantity":         {"type": "integer", "minimum": 1},
            "bouquet_price":            {"type": "number",  "minimum": 0},
            "variant_bouquet_title":    {"type": "string"},
            "variant_bouquet_data":     {"type": "object"},
            "additional_product_name":  {"type": "string"},
            "additional_product_quantity":{"type": "integer", "minimum": 0},
            "additional_product_price": {"type": "number",  "minimum": 0},
            "description_order":        {"type": "string"},
            "delivery":                 {"type": "boolean"},
            "delivery_address":         {"type": "string"},
            "delivery_street":          {"type": "string"},
            "delivery_house":           {"type": "string"},
            "delivery_building":        {"type": "string"},
            "delivery_apartment":       {"type": "string"},
            "delivery_comments":        {"type": "string"},
            "delivery_contact":         {"type": "string"},
            "delivery_phone":           {"type": "string"},
            "delivery_datetime":        {"type": "string", "format": "date-time"},
            "total_cost":               {"type": "number",  "minimum": 0},
            "customer_name":            {"type": "string"},
            "customer_phone":           {"type": "string"},
            "customer_gender":          {"type": "string"},
            "customer_instagram":       {"type": "string"},
        },
        "required": [
            "bot_id","bouquet_title","bouquet_quantity","bouquet_price",
            "variant_bouquet_title","variant_bouquet_data",
            "additional_product_name","additional_product_quantity",
            "additional_product_price","description_order","delivery",
            "delivery_address","delivery_street","delivery_house",
            "delivery_building","delivery_apartment","delivery_comments",
            "delivery_contact","delivery_phone","delivery_datetime",
            "total_cost","customer_name","customer_phone",
            "customer_gender","customer_instagram"
        ]
    },
    on_invoke_tool=order_data_collection,
    strict_json_schema=True
)