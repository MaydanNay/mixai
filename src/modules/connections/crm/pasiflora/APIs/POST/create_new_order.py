import json
import uuid
import time
import aiohttp
import asyncio
import logging
import textwrap
from datetime import datetime, timezone, timedelta

from src.database.db_connection import db_conn
from src.modules.connections.crm.cache.db_cache import cache_pasiflora
from src.modules.bot.AI_Consultant.check_or_create_customer import check_or_create_customer
from src.modules.connections.crm.pasiflora.APIs.pasiflora_connection import pasiflora_connection

# async def get_bouquet_id(bouquet_name: str, timeout: int = 20):
#     logging.info(f"Получено название букета {bouquet_name}")
#     pool = await db_conn.init_db_pool()
#     start_time = time.time()
#     while True:
#         async with pool.acquire() as conn:
#             query = r"""
#                 SELECT 
#                     bouquet_id,
#                     substring(bouquet_title from '^(.*?)\s*\(') AS bouquet_name_extracted,
#                     substring(bouquet_title from '\((.*?)\)') AS variant_bouquet_title
#                 FROM pasiflora.bouquets_showcase 
#                 WHERE LOWER(substring(bouquet_title from '^(.*?)\s*\(')) = LOWER($1)
#             """
#             row = await conn.fetchrow(query, bouquet_name)
#             if row:
#                 logging.info(f"Получено название букета: {row}")
#                 return {"id": row["bouquet_id"], "variant_bouquet_title": row["variant_bouquet_title"]}
#         if time.time() - start_time >= timeout:
#             logging.error("Информация о букете не найдена после нескольких попыток.")
#             return None
#         await asyncio.sleep(1)

async def get_bouquet_id(bouquet_name: str, timeout: int = 20):
    start_time = time.time()
    while True:
        selected_bouquet = cache_pasiflora.get_showcase(bouquet_name)
        if selected_bouquet:
            selected_bouquet_id = selected_bouquet.get("bouquet_id")
            # Сохраняем идентификатор в отдельной переменной или свойстве объекта
            selected_bouquet_id = selected_bouquet_id
        else:
            # Обработка ситуации, когда букет не найден
            selected_bouquet_id = None
        if time.time() - start_time >= timeout:
            logging.error("Информация о букете не найдена после нескольких попыток.")
            return None
        await asyncio.sleep(1)


async def get_bouquet_data(bouquet_name, variant_bouquet_title, timeout: int = 20):
    pool = await db_conn.init_db_pool()
    start_time = time.time()
    while True:
        async with pool.acquire() as conn:
            query = r"""
                SELECT 
                    id, included_compositions, included_price,
                    included_composition_item_type AS composition_item_type, 
                    included_composition_item_id
                FROM pasiflora.specifications
                WHERE title = $1
                  AND ((included_variant_title = $2) OR (included_variant_title IS NULL AND $2 IS NULL))
            """
            record = await conn.fetchrow(query, bouquet_name, variant_bouquet_title)
            if record:
                result = {}
                jsonb_fields = {
                    "included_compositions",
                    "included_price",
                    "composition_item_type",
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
            logging.error("Информация о букете не найдена после нескольких попыток (get_bouquet_data).")
            return None
        await asyncio.sleep(1)

async def process_order_data(bot_id, order_data):
    # Извлечение данных о букете
    bouquet = order_data.get('bouquet', {})
    bouquet_name = bouquet.get('name')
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
    timeout = 40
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

    bouquet_id = None
    
    bouquet_info = await get_bouquet_id(bouquet_name)
    if bouquet_info:
        bouquet_id = bouquet_info["id"]
        if bouquet_id is None:
            logging.error("bouquet_id не определен.")
        variant_bouquet_title = bouquet_info["variant_bouquet_title"]
        if variant_bouquet_title is None:
            logging.error("variant_bouquet_title не определен.")

    bouquet_data = await get_bouquet_data(bouquet_name, variant_bouquet_title)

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
            "name": bouquet_name,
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

# Генерирует структуру order для каждого элемента из order_items.
def create_order_lines(order_items):
    order_lines = []
    for item in order_items:
        composition_qty = item.get("qty", 1)
        item_price = float(item.get("price", 0))
        try:
            qty_num = float(composition_qty)
            if qty_num != 0:
                price = item_price / qty_num
            else:
                logging.error(f"qty_num равен нулю, деление невозможно для значения item_price={item_price}")
                price = 0.0

            amount = item_price
            totalAmount = float(item_price)
            totalAmount_str = f"{totalAmount:.2f}"
        except Exception as e:
            logging.error(f"Ошибка при вычислении totalAmount: {e}")
            amount = 0.0
            totalAmount_str = "0.00"
            logging.error(f"Ошибка вычисления: amount={amount}, item_price={item_price}, composition_qty={composition_qty}")
        
        order_line = {
            "type": "order-lines",
            "id": str(uuid.uuid4()),
            "attributes": {
                "qty": composition_qty,
                "price": price,
                "amount": amount,
                "totalAmount": totalAmount_str,
                "totalAmountWithDiscount": totalAmount_str,
                "manualSetting": False,
            },
            "relationships": {
                "item": {
                    "data": {
                        "id": item.get("composition_item_id"),
                        "type": item.get("composition_item_type")
                    }
                },
                "bouquet": {
                    "data": {
                        "type": "bouquets",
                        "id": item.get("bouquet_id")
                    }
                },
            },
        }
        order_lines.append(order_line)
    
    return {"data": order_lines}

async def create_order(bot_id, order_data, customer_id, bouquet_id, bouquet_data):
    # auth_data = pasiflora_connection(bot_id)
    auth_data = await pasiflora_connection(bot_id)
    BASE_URL = auth_data[2]
    headers = auth_data[3]
    
    url = f'{BASE_URL}/orders'
    
    bouquet = order_data.get('bouquet', {})
    bouquet_name = bouquet.get('name')
    bouquet_quantity = bouquet.get('quantity')
    variant_bouquet_title = bouquet.get('variant_bouquet_title')
    lines_data = None

    # Если bouquet_id равен None, оставляем lines_data равным None
    if bouquet_id is None:
        logging.info("bouquet_id is None, lines_data будет None")
        lines_data = None

    # Формируем order_items из bouquet_data
    elif bouquet_data:
        included_compositions = bouquet_data.get("included_compositions", [])
        composition_item_types = bouquet_data.get("composition_item_type", [])
        composition_item_ids = bouquet_data.get("included_composition_item_id", [])
        
        order_items = []
        for i, composition in enumerate(included_compositions):
            qty = composition.get("qty", 1)
            comp_prices = composition.get("prices", [])
            item_price = 0
            if comp_prices and isinstance(comp_prices, list):
                item_price = comp_prices[0].get("priceValue", 0)

            # Сначала определяем comp_id, затем получаем amount_value из price_map
            comp_id = composition_item_ids[i] if i < len(composition_item_ids) else ""
            comp_type = composition_item_types[i] if i < len(composition_item_types) else ""
            order_item = {
                "qty": qty,
                "price": item_price,
                "composition_item_id": comp_id,
                "composition_item_type": comp_type,
                "bouquet_id": bouquet_id
            }
            order_items.append(order_item)

        lines_data = create_order_lines(order_items)
        logging.info(f"lines_data {json.dumps(lines_data, indent=4, ensure_ascii=False)}")
    
    else:
        logging.info("bouquet_data не найден, lines_data будет None")
        lines_data = None

    now = datetime.now(timezone.utc)
    createdAt = now.isoformat(timespec='seconds')
    date_str = now.strftime("%Y-%m-%d")
    updatedAt = createdAt

    description = textwrap.dedent(f"""
        Название букета: {bouquet_name} ({variant_bouquet_title}) - {bouquet_quantity} букет(а)\n
    """
    ).strip()

    # Обработка даты доставки
    delivery_datetime = order_data.get("delivery_details", {}).get("delivery_datetime")
    dueTime = None
    deliveryTimeFrom = None

    if delivery_datetime:
        try:
            dt = datetime.fromisoformat(delivery_datetime)
            crm_timezone = timezone(timedelta(hours=5))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=crm_timezone)
            else:
                dt = dt.astimezone(crm_timezone)
            dt_adjusted = dt - timedelta(hours=5)
            dueTime = dt_adjusted.isoformat(timespec="seconds")
            dt_from = dt_adjusted - timedelta(hours=1)
            deliveryTimeFrom = dt_from.isoformat(timespec="seconds")
        except Exception as e:
            logging.error(f"Ошибка парсинга delivery_datetime: {delivery_datetime}, ошибка: {e}")
            dueTime = None
            deliveryTimeFrom = None

    payload = {
        "data": {
            "type": "orders",
            "attributes": {
                "status": "new",
                "date": date_str,
                "docNo": "AI_" + uuid.uuid4().hex[:7],
                "description": description,
                "budget": order_data.get("total_cost"),
                "dueTime": dueTime,
                "delivery": order_data.get("delivery"),
                "deliveryComments": f'Адрес доставки: {order_data.get("delivery_details", {}).get("delivery_address", "")}',
                "deliveryCity": "Уральск",
                "deliveryStreet": order_data.get("delivery_details", {}).get("delivery_street", ""),
                "deliveryHouse": order_data.get("delivery_details", {}).get("delivery_house", ""),
                "deliveryApartment": order_data.get("delivery_details", {}).get("delivery_apartment", ""),
                "deliveryBuilding": order_data.get("delivery_details", {}).get("delivery_building", ""),
                "deliveryTimeFrom": deliveryTimeFrom,
                "deliveryTimeTo": dueTime,
                "deliveryContact": order_data.get("delivery_details", {}).get("delivery_contact", ""),
                "deliveryPhoneNumber": order_data.get("delivery_details", {}).get("delivery_phone", ""),
                "createdAt": createdAt,
                "updatedAt": updatedAt,
                "fiscal": False,
                "byBonuses": False,
                "deliveryPhoneCode": "7",
            },
            "relationships": {
                "source": {
                    "data": {
                        "id": "fbd7aeac-ea2b-4fbe-8e5a-664d46fdab4b",
                        "type": "order-sources"
                    }
                },
                "store": {
                    "data": {
                        "id": "fc895a17-4c4b-42fc-bfde-bc0159456b2b",
                        "type": "stores"
                    }
                },
                "customer": {
                    "data": {
                        "type": "customers", 
                        "id": customer_id
                    }
                },
                "createdBy": {
                    "data": {
                        "type": "workers",
                        "id": "4af22b9e-3bbd-44ed-9ccf-d3f589a413cd"
                    }
                },
                "lines": lines_data,
                "courier": {
                    "data": None
                },
                "discounts": {
                    "data": []
                },
                "florist": {
                    "data": None
                },
                "images": {
                    "data": []
                },
                "updatedBy": {
                    "data": None
                }
            },
        }
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status == 201:
                    data = await response.json()
                    logging.info("Заказ успешно создан!")
                    logging.info(json.dumps(data, indent=4, ensure_ascii=False))
                    return data
                else:
                    text = await response.text()
                    logging.error(f"Ошибка: {response.status}")
                    logging.error(text)
                    return False
    except Exception as e:
        logging.error(f"Ошибка при выполнении запроса: {e}", exc_info=True)
        return False