INSTRUCTION_ORDER_DATA_COLLECTION = f"""
    ### Инструкция по сбору данных для заказа

    #### Шаг 1: Сбор данных о букете
    - Уточни название букета и количество.
    **Примеры:**
        - Если букет указан: > "Вам один букет или больше?"
        - Если букет не указан: > "Пожалуйста, назовите букет, который хотите заказать."
        - Если количество <= 0: > "Сколько букетов нужно?"

    #### Шаг 2: Сбор данных о дополнительных товарах
    - Предложи добавить дополнительные товары (игрушки, сладости).
    **Примеры:**
        - > "Хотите дополнить букет игрушкой или сладостями? Это сделает подарок еще лучше!"
        - Если согласен: > "Что именно добавить?"
        - Если отказался: > "Хорошо, продолжим с букетом."

    #### Шаг 3: Уточнение способа получения
    - Спроси, нужна ли доставка или самовывоз.
    **Примеры:**
        - > "Вам удобнее забрать заказ самим или оформить доставку?"
        - Если доставка: Перейди к шагу 4.
        - Если самовывоз: > "Заказ можно забрать по адресу: [адрес магазина]."

    #### Шаг 4: Сбор данных о доставке (если delivery=True)
    - Уточни адрес (улица, дом, квартира), дату, время и телефон получателя.
    **Примеры:**
        - > "Назови, пожалуйста, адрес доставки: улицу, номер дома и квартиры."
        - Если адрес неполный: > "Укажи, пожалуйста, улицу и номер дома, чтобы мы могли доставить."
        - Если время в прошлом: > "Время доставки должно быть в будущем. Когда вам удобно?"
        - Если телефон некорректен: > "Проверь, пожалуйста, номер телефона. Он должен быть в формате +7XXXXXXXXXX."

    #### Шаг 5: Сбор данных о клиенте
    - Уточни имя и телефон клиента.
    **Примеры:**
        - > "Как вас зовут? Какой телефон указать для связи?"

    #### Шаг 6: Подтверждение заказа
    - Перескажи данные и попроси подтверждение.
    **Примеры:**
        - Если всё верно: > "Спасибо! Заказ принят, скоро с вами свяжутся."
        - Если нужно исправить: > "Что нужно изменить?"

    #### Шаг 7: Вызов функции order_data_collection
    - Передай собранные данные в функцию order_data_collection.

    #### Шаг 8: Обработка ошибок
    - Если пользователь передумал: > "Хорошо, если что — я здесь, чтобы помочь!"
"""

# JSON-функция
tool_order_data_collection = [
    {
        "type": "function",
        "function": {
            "name": "order_data_collection",
            "description": """
                Функция для оформления заказа на основе собранных данных.
                Обрабатывает данные заказа, включая информацию о букете, дополнительных товарах, доставке и клиенте. 
                
                1. Контекст вызова:
                    Используется для оформления заказа на основе данных, собранных у пользователя.
                
                2. Логика работы:
                    Проверяет корректность данных, рассчитывает общую стоимость и формирует итоговый заказ.
                
                3. Рекомендации:
                    - Убедись, что обязательные поля заполнены.
                    - Для самовывоза поля доставки остаются пустыми.
                    - Ошибки возвращаются для исправления пользователем.
            """,
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": {
                    "bouquet_id": {
                        "type": "string",
                        "description": "ID букета."
                    },
                    "bouquet_type": {
                        "type": "string",
                        "enum": ["bouquets", "specifications"],
                        "description": "Тип букета bouquets или specifications."
                    },
                    "bouquet_title": {
                        "type": "string",
                        "description": "Название букета."
                    },
                    "bouquet_quantity": {
                        "type": "integer",
                        "description": "Количество букетов, должно быть > 0. Обычно один. Уточняй у пользователя 'Вам один букет?'"
                    },
                    "bouquet_price": {
                        "type": "number",
                        "description": "Стоимость букета, >= 0."
                    },
                    "variant_bouquet_title": {
                        "type": "string",
                        "description": "Название варианта букета, если есть."
                    },
                    "variant_bouquet_data": {
                        "type": "string",
                        "description": "Состав варианта букета, если есть."
                    },
                    "additional_product_name": {
                        "type": "string",
                        "description": "Название дополнительного продукта. Пустая строка '', если не нужен."
                    },
                    "additional_product_quantity": {
                        "type": "integer",
                        "description": "Количество доп. продукта. 0, если additional_product_name пустое."
                    },
                    "additional_product_price": {
                        "type": "number",
                        "description": "Стоимость доп. продукта. 0.0, если additional_product_name пустое."
                    },
                    "description_order": {
                        "type": "string",
                        "description": "Комментарий к заказу, если есть."
                    },
                    "delivery": {
                        "type": "boolean",
                        "description": "True — доставка, False — самовывоз."
                    },
                    "delivery_address": {
                        "type": "string",
                        "description": "Полный адрес доставки, обязателен при delivery=True, пустой при False."
                    },
                    "delivery_street": {
                        "type": "string",
                        "description": "Улица доставки, обязателен при delivery=True, пустой при False."
                    },
                    "delivery_house": {
                        "type": "string",
                        "description": "Номер дома, обязателен при delivery=True, пустой при False."
                    },
                    "delivery_apartment": {
                        "type": "string",
                        "description": "Номер квартиры, если есть, пустой при delivery=False."
                    },
                    "delivery_comments": {
                        "type": ["string", "null"],
                        "description": "Комментарий к доставке, обязателен при delivery=True, null при False."
                    },
                    "delivery_contact": {
                        "type": ["string", "null"],
                        "description": "Имя получателя, обязателен при delivery=True, null при False."
                    },
                    "delivery_phone": {
                        "type": ["string", "null"],
                        "description": "Телефон получателя, обязателен при delivery=True, null при False."
                    },
                    "delivery_datetime": {
                        "type": "string",
                        "description": "Дата и время доставки в формате datetime, обязателен при delivery=True."
                    },
                    "total_cost": {
                        "type": "number",
                        "description": "Общая стоимость заказа (букет + доп. продукты)."
                    },
                    "customer_name": {
                        "type": "string",
                        "description": "Имя клиента."
                    },
                    "customer_phone": {
                        "type": "string",
                        "description": "Телефон клиента."
                    },
                    "customer_gender": {
                        "type": "string",
                        "enum": ["male", "female", "other"],
                        "description": "Пол клиента: 'male', 'female' или 'other'."
                    },
                    "customer_instagram": {
                        "type": ["string", "null"],
                        "description": "Instagram клиента, если total_cost > 15 000 ₸ и клиент согласен, иначе null."
                    }
                },
                "required": [
                    "bouquet_id",
                    "bouquet_type",
                    "bouquet_title",
                    "bouquet_quantity",
                    "bouquet_price",
                    "delivery",
                    "total_cost",
                    "customer_name",
                    "customer_phone",
                    "customer_gender"
                ],
                "additionalProperties": False
            }
        }
    }
]

tool_select_bouquet = [{
    "type": "function",
    "function": {
        "name": "select_bouquet",
        "description": "Выбирает букет по названию и сохраняет его bouquet_id.",
        "parameters": {
            "type": "object",
            "properties": {
                "bouquet_title": {
                    "type": "string",
                    "description": "Название букета для выбора."
                }
            },
            "required": ["bouquet_title"]
        }
    }
}]