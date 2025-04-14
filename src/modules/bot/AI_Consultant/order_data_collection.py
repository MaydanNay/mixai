import logging

from src.modules.bot.utils.phone_verification import phone_verification
from src.modules.connections.telegram.telegram_bot import order_manager
from src.modules.connections.crm.pasiflora.APIs.POST.create_new_order import process_order_data

async def order_data_collection(
    bot_id: str,
    bouquet_id: str,
    bouquet_name: str, 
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
    delivery_phone: int, 
    delivery_datetime: str,
    total_cost: float,
    customer_name: str, 
    customer_phone: str,
    customer_gender: str,
    customer_instagram: str
):
    logging.info(f"bouquet_id {bouquet_id}")
    # Обработка данных букета
    if not bouquet_id.strip():
        logging.error("Ошибка: bouquet_id пустое")
        return {"error": "bouquet_id не может быть пустым"}
    if not bouquet_name.strip():
        logging.error("Ошибка: Название букета пустое")
        return {"error": "Название букета не может быть пустым"}
    if bouquet_quantity <= 0:
        logging.error("Ошибка: Неверное количество букета: %s", bouquet_quantity)
        return {"error": "Количество букета должно быть больше нуля"}
    if bouquet_price < 0:
        logging.error("Ошибка: Отрицательная стоимость букета: %s", bouquet_price)
        return {"error": "Стоимость букета не может быть отрицательной"}
    
    # Обработка данных дополнительного продукта
    if additional_product_name is None or not additional_product_name.strip():
        additional_product_name = ""
        additional_product_quantity = 0
        additional_product_price = 0.0
    else:
        if additional_product_quantity <= 0:
            logging.error("Ошибка: Неверное количество дополнительного продукта: %s", additional_product_quantity)
            return {"error": "Количество дополнительного продукта должно быть больше нуля"}
        if additional_product_price < 0:
            logging.error("Ошибка: Отрицательная стоимость дополнительного продукта: %s", additional_product_price)
            return {"error": "Стоимость дополнительного продукта не может быть отрицательной"}
    
    # Обработка данных доставки
    if not isinstance(delivery, bool):
        logging.error("Ошибка: Тип доставки должен быть булевым, получено: %s", type(delivery))
        return {"error": "Тип доставки должен быть boolean"}
    if delivery:
        if not delivery_address or not delivery_address.strip():
            logging.error("Ошибка: Адрес доставки не должен быть пустым")
            return {"error": "Адрес доставки не должен быть пустым"}
        else:
            logging.info("Адрес доставки получен")
    delivery_phone = await phone_verification(delivery_phone)
    if isinstance(delivery_phone, dict) and "error" in delivery_phone:
        logging.error("Ошибка при обработке номера телефона получателя: %s", delivery_phone["error"])
        return delivery_phone

    # Обработка данных клиента
    customer_phone = await phone_verification(customer_phone)
    if isinstance(customer_phone, dict) and "error" in customer_phone:
        logging.error("Ошибка при обработке номера телефона отправителя: %s", customer_phone["error"])
        return customer_phone
    if not customer_name.strip():
        logging.error("Ошибка: Имя клиента пустое")
        return {"error": "Имя клиента не может быть пустым"}
    if not customer_gender.strip():
        logging.error("Ошибка: Пол клиента пустой")
        return {"error": "Пол не может быть пустым"}
    
    # Формирование данных заказа
    order_data = {
        "bot_id": bot_id,
        "bouquet": {
            "id": bouquet_id,
            "name": bouquet_name,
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
        "customer_instagram": customer_instagram,
        "customer_gender": customer_gender,
    }
    # Сохраняем данные заказа в очередь
    await process_order_data(bot_id, order_data)
    await order_manager.enqueue_order(bot_id, order_data)

    logging.info(f"[COLLECTION] Заказ обработан и сохранён: {order_data}")

    return order_data