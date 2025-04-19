import logging
from pydantic import ValidationError

from src.modules.bot.models.order_data import OrderData
from src.modules.connections.telegram.telegram_bot import order_manager
from src.modules.bot.utils.phone_verification import phone_verification
from src.modules.bot.AI_Consultant.process_order_data import process_order_data

async def order_data_collection(data: OrderData):
    """
    Сбор и проверка данных для оформления заказа пользователя
    """
    try:
        # Проверяем данные букета
        if not data.bouquet_id.strip():
            logging.error("Ошибка: bouquet_id пустое")
            return {"error": "bouquet_id не может быть пустым"}
        if not data.bouquet_title.strip():
            logging.error("Ошибка: Название букета пустое")
            return {"error": "Название букета не может быть пустым"}
        if data.bouquet_quantity <= 0:
            logging.error(f"Ошибка: Неверное количество букета: {data.bouquet_quantity}")
            return {"error": "Количество букета должно быть больше нуля"}
        if data.bouquet_price < 0:
            logging.error(f"Ошибка: Отрицательная стоимость букета: {data.bouquet_price}")
            return {"error": "Стоимость букета не может быть отрицательной"}

        # Проверяем данные дополнительного продукта и устанавливаем значения по умолчанию, если имя пустое
        if not data.additional_product_name.strip():
            add_name = ""
            add_qty = 0
            add_price = 0.0
        else:
            add_name = data.additional_product_name
            add_qty = data.additional_product_quantity
            add_price = data.additional_product_price
            if add_qty <= 0:
                logging.error(f"Ошибка: Неверное кол-во доп. продукта: {add_qty}")
                return {"error": "Количество дополнительного продукта должно быть больше нуля"}
            if add_price < 0:
                logging.error(f"Ошибка: Отрицательная стоимость доп. продукта: {add_price}")
                return {"error": "Стоимость дополнительного продукта не может быть отрицательной"}

        # Проверяем данные доставки
        if not isinstance(data.delivery, bool):
            logging.error(f"Ошибка: Тип доставки должен быть boolean, получено: {type(data.delivery)}")
            return {"error": "Тип доставки должен быть boolean"}
        if data.delivery:
            if not data.delivery_address.strip():
                logging.error("Ошибка: Адрес доставки пустой")
                return {"error": "Адрес доставки не должен быть пустым"}
        # Проверяем телефон получателя
        verified_delivery_phone = await phone_verification(data.delivery_phone)
        if isinstance(verified_delivery_phone, dict) and "error" in verified_delivery_phone:
            logging.error(f"Ошибка при проверке телефона получателя: {verified_delivery_phone['error']}")
            return verified_delivery_phone

        # Проверяем данные клиента
        if not data.customer_phone.strip():
            logging.error("Ошибка: customer_phone пустой")
            return {"error": "customer_phone не должен быть пустым"}
        verified_customer_phone = await phone_verification(data.customer_phone)
        if isinstance(verified_customer_phone, dict) and "error" in verified_customer_phone:
            logging.error(f"Ошибка при проверке телефона отправителя: {verified_customer_phone['error']}")
            return verified_customer_phone
        if not data.customer_name.strip():
            logging.error("Ошибка: customer_name пустое")
            return {"error": "customer_name не может быть пустым"}
        if not data.customer_gender.strip():
            logging.error("Ошибка: customer_gender пустой")
            return {"error": "customer_gender не может быть пустым"}

        # Формируем итоговый словарь заказа
        order_payload = {
            "bot_id": data.bot_id,
            "bouquet": {
                "id": data.bouquet_id,
                "name": data.bouquet_title,
                "type": data.bouquet_type,
                "quantity": data.bouquet_quantity,
                "price": data.bouquet_price,
                "variant_bouquet_title": data.variant_bouquet_title,
                "variant_bouquet_data": data.variant_bouquet_data,
            },
            "additional_product": {
                "name": add_name,
                "quantity": add_qty,
                "price": add_price
            },
            "description_order": data.description_order,
            "delivery": data.delivery,
            "delivery_details": {
                "address": data.delivery_address,
                "street": data.delivery_street,
                "house": data.delivery_house,
                "building": data.delivery_building,
                "apartment": data.delivery_apartment,
                "comments": data.delivery_comments,
                "contact": data.delivery_contact,
                "phone": verified_delivery_phone,
                "datetime": data.delivery_datetime
            },
            "total_cost": data.total_cost,
            "customer_name": data.customer_name,
            "customer_phone": verified_customer_phone,
            "customer_gender": data.customer_gender,
            "customer_instagram": data.customer_instagram,
        }

        # Сохраняем и ставим в очередь
        await process_order_data(data.bot_id, order_payload)
        logging.info(f"[COLLECTION] Заказ сформирован: {order_payload}")
        await order_manager.enqueue_order(data.bot_id, order_payload)

        return order_payload

    except ValidationError as ve:
        logging.error(f"Ошибка валидации данных: {ve}")
        return {"error": "Некорректные данные заказа"}
    except Exception as e:
        logging.error(f"Неожиданная ошибка при сборе заказа: {e}")
        return {"error": "Внутренняя ошибка сервера"}
