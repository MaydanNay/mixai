import logging

from src.modules.connections.telegram.telegram_bot import order_manager
from src.modules.bot.utils.phone_verification import phone_verification
from src.modules.bot.AI_Consultant.process_order_data import process_order_data

async def order_data_collection(
    bot_id: str,
    bouquet_id: str,
    bouquet_title: str,
    bouquet_type: str,
    bouquet_quantity: int, 
    bouquet_price: float,
    variant_bouquet_title: str, 
    variant_bouquet_data: str,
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
    customer_instagram: str
):
    """
    Сбор и проверка данных для оформления заказа пользователя
        Args:
            bouquet_id - id букета
            bouquet_title - название букета
            bouquet_type - тип букета
    """
    try:
        # Обработка данных букета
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
        
        # Обработка данных дополнительного продукта
        if additional_product_name is None or not additional_product_name.strip():
            additional_product_name = ""
            additional_product_quantity = 0
            additional_product_price = 0.0
        else:
            if additional_product_quantity <= 0:
                logging.error(f"Ошибка: Неверное количество дополнительного продукта: {additional_product_quantity}")
                return {"error": "Количество дополнительного продукта должно быть больше нуля"}
            if additional_product_price < 0:
                logging.error(f"Ошибка: Отрицательная стоимость дополнительного продукта: {additional_product_price}")
                return {"error": "Стоимость дополнительного продукта не может быть отрицательной"}
        
        # Обработка данных доставки
        if not isinstance(delivery, bool):
            logging.error(f"Ошибка: Тип доставки должен быть булевым, получено: {type(delivery)}")
            return {"error": "Тип доставки должен быть boolean"}
        if delivery:
            if not delivery_address or not delivery_address.strip():
                logging.error("Ошибка: Адрес доставки не должен быть пустым")
                return {"error": "Адрес доставки не должен быть пустым"}
            else:
                logging.info("Адрес доставки получен")
        delivery_phone = await phone_verification(delivery_phone)
        if isinstance(delivery_phone, dict) and "error" in delivery_phone:
            logging.error(f"Ошибка при обработке номера телефона получателя: {delivery_phone['error']}")
            return delivery_phone

        # Обработка данных клиента
        if not customer_phone or not str(customer_phone).strip():
            return {"error": "customer_phone не должен быть пустым"}
        customer_phone = await phone_verification(customer_phone)
        if isinstance(customer_phone, dict) and "error" in customer_phone:
            logging.error(f"Ошибка при обработке номера телефона отправителя: {customer_phone['error']}")
            return customer_phone
        if not customer_name.strip():
            logging.error("Ошибка: Имя клиента пустое")
            return {"error": "customer_name не может быть пустым"}
        if not customer_gender.strip():
            logging.error("Ошибка: Пол клиента пустой")
            return {"error": "customer_gender не может быть пустым, определи пол клиента по customer_name"}
        
        # Формирование данных заказа
        order_data = {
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
                "name": additional_product_name,
                "quantity": additional_product_quantity,
                "price": additional_product_price
            },
            "description_order": description_order,
            "delivery": delivery,
            "delivery_details": {
                "delivery_address": delivery_address,
                "delivery_street": delivery_street,
                "delivery_house": delivery_house,
                "delivery_building": delivery_building,
                "delivery_apartment": delivery_apartment,
                "delivery_comments": delivery_comments,
                "delivery_contact": delivery_contact,
                "delivery_phone": delivery_phone,
                "delivery_datetime": delivery_datetime
            },
            "total_cost": total_cost,
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "customer_gender": customer_gender,
            "customer_instagram": customer_instagram,
        }
        # Сохраняем данные заказа в очередь
        await process_order_data(bot_id, order_data)
        await order_manager.enqueue_order(bot_id, order_data)

        logging.info(f"[COLLECTION] Заказ обработан и сохранён: {order_data}")

        return order_data
    except KeyError as e:
        logging.error(f"Отсутствует обязательный параметр: {str(e)}")
        return {"error": f"Отсутствует обязательный параметр: {str(e)}"}
