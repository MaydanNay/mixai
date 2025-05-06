import json
import uuid
import aiohttp
import logging
import textwrap
from datetime import datetime, timezone, timedelta

from src.modules.connections.pasiflora.APIs.pasiflora_connection import pasiflora_connection

def create_order_lines(order_items):
    """
    Генерирует структуру order для каждого элемента из order_items
    """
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
                        "id": item.get("included_composition_item_id"),
                        "type": item.get("included_composition_item_type")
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

async def create_order(agent_id, order_data, customer_id, bouquet_id, bouquet_data):
    """
    Отправляет POST запрос на создание заказа в Pasiflora
    """
    auth_data = await pasiflora_connection(agent_id)
    BASE_URL = auth_data[2]
    headers = auth_data[3]
    url = f'{BASE_URL}/orders'
    
    bouquet = order_data.get('bouquet', {})
    bouquet_title = bouquet.get('name')
    bouquet_type = bouquet.get("type")
    bouquet_quantity = bouquet.get('quantity')
    variant_bouquet_title = bouquet.get('variant_bouquet_title')
    lines_data = None

    # Если bouquet_id равен None, оставляем lines_data равным None
    if bouquet_id is None:
        logging.info("bouquet_id is None, lines_data будет None")
        lines_data = None

    # Формируем order_items из bouquet_data
    elif bouquet_data:
        order_items = []
        included_compositions = bouquet_data.get("included_compositions", [])
        included_composition_item_id = bouquet_data.get("included_composition_item_id", [])
        included_composition_item_type = bouquet_data.get("included_composition_item_type", [])
        
        for i, composition in enumerate(included_compositions):
            item_price = 0
            qty = composition.get("qty", 1)

            if bouquet_type == "bouquets":
                item_price = composition.get("price", 0)
            elif bouquet_type == "specifications":
                comp_prices = composition.get("prices", [])
                if comp_prices and isinstance(comp_prices, list):
                    item_price = comp_prices[0].get("priceValue", 0)
            
            # Сначала определяем comp_id, затем получаем amount_value из price_map
            comp_id = included_composition_item_id[i] if i < len(included_composition_item_id) else ""
            comp_type = included_composition_item_type[i] if i < len(included_composition_item_type) else ""
            order_item = {
                "qty": qty,
                "price": item_price,
                "included_composition_item_id": comp_id,
                "included_composition_item_type": comp_type,
                "bouquet_id": bouquet_id
            }
            order_items.append(order_item)
        
        lines_data = create_order_lines(order_items)
        logging.info(f"lines_data {json.dumps(lines_data, indent=4, ensure_ascii=False)}")
    else:
        logging.info("bouquet_data не найден, lines_data будет None")
        lines_data = None

    now = datetime.now(timezone.utc)

    description = textwrap.dedent(f"""
        Название букета: {bouquet_title} ({variant_bouquet_title}) - {bouquet_quantity} букет(а)\n
    """).strip()

    # Обработка даты доставки
    dueTime = None
    deliveryTimeFrom = None
    delivery_datetime = order_data.get("delivery_details", {}).get("delivery_datetime")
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
                "date": now.strftime("%Y-%m-%d"),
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
                "createdAt": now.isoformat(timespec='seconds'),
                "updatedAt": now.isoformat(timespec='seconds'),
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

    logging.info(f"Заказ: {payload}")
    # try:
    #     async with aiohttp.ClientSession() as session:
    #         async with session.post(url, headers=headers, json=payload) as response:
    #             if response.status == 201:
    #                 data = await response.json()
    #                 logging.info("Заказ успешно создан!")
    #                 logging.info(json.dumps(data, indent=4, ensure_ascii=False))
    #                 return data
    #             else:
    #                 text = await response.text()
    #                 logging.error(f"Ошибка: {response.status}")
    #                 logging.error(text)
    #                 return False
    # except Exception as e:
    #     logging.error(f"Ошибка при выполнении запроса: {e}", exc_info=True)
    #     return False