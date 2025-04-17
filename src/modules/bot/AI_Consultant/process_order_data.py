import json
import time
import asyncio
import logging

from src.database.db_connection import db_conn
from src.modules.connections.crm.pasiflora.APIs.POST.create_new_order import create_order
from src.modules.bot.AI_Consultant.check_or_create_customer import check_or_create_customer

async def get_showcase_data(bouquet_id, bouquet_title, timeout: int = 20):
    pool = await db_conn.init_db_pool()
    start_time = time.time()
    while True:
        async with pool.acquire() as conn:
            query = r"""
                SELECT 
                    included_compositions,
                    included_composition_item_type, 
                    included_composition_item_id
                FROM pasiflora.bouquets_showcase
                WHERE bouquet_id = $1 AND bouquet_title = $2
            """
            record = await conn.fetchrow(query, bouquet_id, bouquet_title)
            if record:
                result = {}
                jsonb_fields = {
                    "included_compositions",
                    "included_composition_item_type",
                    "included_composition_item_id"
                }
                for key, value in dict(record).items():
                    if key in jsonb_fields:
                        if value is None:
                            result[key] = [] if key == "included_composition_item_id" else None
                        elif isinstance(value, (list, dict, int, float)):
                            result[key] = value
                        elif isinstance(value, str):
                            try:
                                result[key] = json.loads(value)
                            except Exception:
                                result[key] = value
                        else:
                            result[key] = value
                    else:
                        result[key] = str(value) if value is not None else ""
                return result
        if time.time() - start_time >= timeout:
            logging.error("Информация о букете не найдена после нескольких попыток (get_showcase_data).")
            return None
        await asyncio.sleep(1)


async def get_specifications_data(bouquet_title, variant_bouquet_title, timeout: int = 20):
    pool = await db_conn.init_db_pool()
    start_time = time.time()
    while True:
        async with pool.acquire() as conn:
            query = r"""
                SELECT
                    id,
                    included_compositions, 
                    included_price,
                    included_composition_item_type, 
                    included_composition_item_id
                FROM pasiflora.specifications
                WHERE title = $1 AND ((included_variant_title = $2) OR (included_variant_title IS NULL AND $2 IS NULL))
            """
            record = await conn.fetchrow(query, bouquet_title, variant_bouquet_title)
            if record:
                result = {}
                jsonb_fields = {
                    "id",
                    "included_compositions",
                    "included_price",
                    "included_composition_item_type",
                    "included_composition_item_id"
                }
                for key, value in dict(record).items():
                    if key in jsonb_fields:
                        if value is None:
                            result[key] = [] if key == "included_composition_item_id" else None
                        elif isinstance(value, (list, dict, int, float)):
                            result[key] = value
                        elif isinstance(value, str):
                            try:
                                result[key] = json.loads(value)
                            except Exception:
                                result[key] = value
                        else:
                            result[key] = value
                    else:
                        result[key] = str(value) if value is not None else ""
                result['bouquet_variant_title'] = variant_bouquet_title if variant_bouquet_title is not None else ""
                return result
        if time.time() - start_time >= timeout:
            logging.error("Информация о букете не найдена после нескольких попыток (get_specifications_data).")
            return None
        await asyncio.sleep(1)


async def process_order_data(bot_id, order_data):
    """
    Процесс оформления заказа
    """
    # Извлечение данных о букете
    bouquet = order_data.get('bouquet', {})
    bouquet_id = bouquet.get('id')
    bouquet_title = bouquet.get('name')
    bouquet_type = bouquet.get('type')
    bouquet_quantity = bouquet.get('quantity')
    bouquet_price = bouquet.get('price')
    variant_bouquet_title = bouquet.get('variant_bouquet_title')

    # Извлечение данных о дополнительном продукте
    additional_product = order_data.get('additional_product', {})
    additional_product_name = additional_product.get('name')
    additional_product_quantity = additional_product.get('quantity')
    additional_product_price = additional_product.get('price')

    description_order = order_data.get('description_order')

    # Извлечение типа заказа
    delivery = order_data.get('delivery')
    delivery_details = order_data.get('delivery_details', {})
    delivery_address = delivery_details.get('delivery_address')
    delivery_street = delivery_details.get('delivery_street')
    delivery_house = delivery_details.get('delivery_house')
    delivery_building = delivery_details.get('delivery_building')
    delivery_apartment = delivery_details.get('delivery_apartment')
    delivery_comments = delivery_details.get('delivery_comments')
    delivery_contact = delivery_details.get('delivery_contact')
    delivery_phone = delivery_details.get('delivery_phone')
    delivery_datetime = delivery_details.get('delivery_datetime')

    # Извлечение общей стоимости
    total_cost = order_data.get('total_cost')

    # Извлечение данных пользователя
    customer_name = order_data.get('customer_name')
    customer_phone = order_data.get('customer_phone')
    customer_gender = order_data.get('customer_gender')
    customer_instagram = order_data.get('customer_instagram')

    # Проверка или создание клиента в системе
    response_ai_pasiflora = await check_or_create_customer(bot_id, customer_name, customer_phone, customer_gender, customer_instagram)
    
    # Ожидание ответа с таймаутом
    timeout = 60
    start_time = time.time()

    while response_ai_pasiflora is None:
        if time.time() - start_time > timeout:
            return {"error": "Время ожидания ответа от сервиса истекло"}
        await asyncio.sleep(1)
        response_ai_pasiflora = await check_or_create_customer(bot_id, customer_name, customer_phone, customer_gender, customer_instagram)
    if "error" in response_ai_pasiflora:
        logging.error(f"Ошибка при получении клиента: {response_ai_pasiflora}")
        customer_id = None
    else:
        customer_id = response_ai_pasiflora.get("ID")

    if bouquet_type == "bouquets":
        bouquet_data = await get_showcase_data(bouquet_id, bouquet_title)

    elif bouquet_type == "specifications":
        bouquet_data = await get_specifications_data(bouquet_title, variant_bouquet_title)
        bouquet_id = bouquet_data.get("id")

    logging.info(f"bouquet_id: {bouquet_id}")
    logging.info(f"bouquet_data: {json.dumps(bouquet_data, indent=4, ensure_ascii=False)}")
    
    response_create_order = await create_order(bot_id, order_data, customer_id, bouquet_id, bouquet_data)
    if response_create_order:
        logging.info("Заказ оформлен в Pasiflora")
    else:
        logging.info("Ошибка в заказе оформления в Pasiflora")

    # Дополнительная обработка данных заказа
    result = {
        "bouquet": {
            "id": bouquet_id,
            "name": bouquet_title,
            "quantity": bouquet_quantity,
            "price": bouquet_price,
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
    }
    logging.info(f"[PROCESS] Обработка заказа завершена: {result}")
    return result