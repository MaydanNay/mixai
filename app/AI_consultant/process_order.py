import time
import asyncio
import re
import logging
import phonenumbers
from phonenumbers.phonenumberutil import NumberParseException
from AI_manager.telegram_bot import order_queue

async def process_user_phone(user_phone):
    """
    Цикличная проверка и обработка номера телефона клиента.
    """
    start_time = time.monotonic()

    # Повторяем попытки в течение 20 секунд
    while time.monotonic() - start_time < 20:
        # Извлекаем только цифры из входной строки
        phone_digits = ''.join(re.findall(r'\d+', str(user_phone)))
        logging.info(f"Номер для обработки: {phone_digits}")
        
        # Если номер начинается с "8" и имеет 11 цифр, заменяем его на формат с кодом страны
        if phone_digits.startswith("8") and len(phone_digits) == 11:
            phone_digits = "+7" + phone_digits[1:]
        try:
            parsed = phonenumbers.parse(phone_digits, "KZ")
            if phonenumbers.is_valid_number(parsed):
                national_number = parsed.national_number
                return str(national_number)
        except NumberParseException as e:
            logging.error(f"Ошибка разбора номера: {e}")
        
        await asyncio.sleep(0.5)
    return {"error": "Не удалось определить номер телефона за 20 секунд"}

async def order_data_collection(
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
    user_name: str,
    user_phone: str,
    user_instagram: str,
    user_gender: str,
):
    # Обработка данных букета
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
    if delivery:  # Если доставка True, то адрес обязателен
        if not delivery_address or not delivery_address.strip():
            logging.error("Ошибка: Адрес доставки не должен быть пустым")
            return {"error": "Адрес доставки не должен быть пустым"}
        else:
            logging.info("Адрес доставки получен")
    delivery_phone = await process_user_phone(delivery_phone)
    if isinstance(delivery_phone, dict) and "error" in delivery_phone:
        logging.error("Ошибка при обработке номера телефона получателя: %s", delivery_phone["error"])
        return delivery_phone

    # Обработка данных клиента
    user_phone = await process_user_phone(user_phone)
    if isinstance(user_phone, dict) and "error" in user_phone:
        logging.error("Ошибка при обработке номера телефона отправителя: %s", user_phone["error"])
        return user_phone
    if not user_name.strip():
        logging.error("Ошибка: Имя клиента пустое")
        return {"error": "Имя клиента не может быть пустым"}
    if not user_gender.strip():
        logging.error("Ошибка: Пол клиента пустой")
        return {"error": "Пол не может быть пустым"}
    
    # Формирование данных заказа
    order_data = {
        "bouquet": {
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
        "user_name": user_name,
        "user_phone": user_phone,
        "user_instagram": user_instagram,
        "user_gender": user_gender,
    }
    logging.info(f"Данные заказа собраны:\n{order_data}")

    # Сохраняем данные заказа в очередь
    await order_queue.put(order_data)
    logging.info(f"[COLLECTION] Заказ обработан и сохранён: {order_data}")

    return order_data