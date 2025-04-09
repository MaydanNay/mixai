# Инструкция по использованию функции order_data_collection
instruction_order_data_collection = f"""
    Инструкция по использованию функции order_data_collection

    1. Контекст вызова:
        Функция order_data_collection предназначена для обработки полного заказа пользователя. Она объединяет данные о выбранном букете, дополнительном товаре (если требуется), информации о доставке и данных клиента, необходимые для оформления заказа и его последующего выполнения.

    2. Параметры вызова:
        - **Данные о букете:**
            - *bouquet_name* (string): Название выбранного букета.
            - *bouquet_quantity* (integer): Количество заказанных букетов (обычно 1, уточните у пользователя).
            - *bouquet_price* (number): Стоимость букета.
            - *variant_bouquet_title* (string): Название выбранного варианта букета.
            - *variant_bouquet_data* (string): Состав или описание выбранного варианта букета.

        - **Данные о дополнительном продукте:**
            - *additional_product_name* (string): Название дополнительного продукта. Если дополнительный товар не требуется, оставьте пустую строку "".
            - *additional_product_quantity* (integer): Количество дополнительного продукта. Если товар не указан, должно быть 0.
            - *additional_product_price* (number): Стоимость дополнительного продукта. Если товар не указан, должно быть 0.0.

        - **Комментарий к заказу:**
            - *description_order* (string): Дополнительный комментарий или пожелания к заказу.

        - **Данные о доставке:**
            - *delivery* (boolean): Тип заказа – true для доставки, false для самовывоза.
            - *delivery_address* (string): Адрес доставки. Обязателен, если delivery = true; для самовывоза – оставьте пустым.
            - *delivery_street* (string): Название улицы из адреса доставки (если delivery = true).
            - *delivery_house* (string): Номер дома для доставки (если delivery = true).
            - *delivery_apartment* (string): Номер квартиры, если указан в адресе доставки (если delivery = true).
            - *delivery_comments* (string): Комментарии к доставке (например, инструкции курьеру). Обязателен при доставке.
            - *delivery_contact* (string): Имя получателя заказа (если доставка).
            - *delivery_phone* (string): Телефон для связи с получателем (если доставка).
            - *delivery_datetime* (string): Дата и время, когда заказ должен быть готов для доставки. Формат – datetime (например, "2025-04-10T16:30:00").

        - **Данные о клиенте:**
            - *total_cost* (number): Общая стоимость заказа (сумма стоимости букета и дополнительного товара, если таковой есть).
            - *user_name* (string): Имя клиента (заказчика).
            - *user_phone* (string): Телефон клиента.
            - *user_instagram* (string): Instagram клиента. Если общая стоимость заказа ниже 15 000 тенге или клиент отказывается от участия в конкурсе, оставьте пустой строкой "".
            - *user_gender* (string): Пол клиента – 'male' для мужского, 'female' для женского, 'other' если определить не удалось.

    3. Логика работы функции:
        Функция order_data_collection принимает все вышеперечисленные данные, обрабатывает их (например, проверяет корректность заполнения, суммирует стоимость) и возвращает объединённый результат заказа. Это позволяет системе далее использовать эти данные для подтверждения заказа, уведомления пользователя и подготовки заказа к сборке.

    4. Рекомендации:
        - Перед вызовом функции убедитесь, что все обязательные параметры присутствуют и заполнены корректно.
        - Если какая-либо информация не требуется (например, для самовывоза данные доставки), убедитесь, что параметры заполнены согласно инструкции (обычно пустой строкой или значением false).
        - В случае возникновения ошибок функция должна вернуть информацию об ошибке, чтобы ассистент смог уведомить пользователя о некорректно заполненных данных.

    Эта инструкция должна помочь вам правильно использовать функцию order_data_collection для обработки заказов.
"""


# json-функций
tool_order_data_collection = [
    {
        "type": "function",
        "function": {
            "name": "order_data_collection",
            "description": "Обрабатывает данные заказа, включая подробную информацию о доставке, и возвращает объединённый результат.",
            "parameters": {
                "type": "object",
                "properties": {

                    # Данные о букете
                    "bouquet_name": {
                        "type": "string",
                        "description": "Название букета"
                    },
                    "bouquet_quantity": {
                        "type": "integer",
                        "description": "Количество букета, обычно один букет. Уточняй у пользователя 'Вам один букет?'"
                    },
                    "bouquet_price": {
                        "type": "number",
                        "description": "Стоимость букета."
                    },
                    "variant_bouquet_title": {
                        "type": "string",
                        "description": "Название варианта букета"
                    },
                    "variant_bouquet_data": {
                        "type": "string",
                        "description": "состав варианта букета"
                    },

                    # Данные о дополнительном продукте
                    "additional_product_name": {
                        "type": "string",
                        "description": 'Название дополнительного продукта, если пользователь согласился. Если дополнительный товар не нужен, нужно оставить пустой строкой "".'
                    },
                    "additional_product_quantity": {
                        "type": "integer",
                        "description": 'Количество дополнительного продукта. Если продукт указан как пустая строчка "" (additional_product_name), должно быть 0.'
                    },
                    "additional_product_price": {
                        "type": "number",
                        "description": 'Стоимость дополнительного продукта. Если продукт указан как пустая строчка "" (additional_product_name), должно быть 0.0.'
                    },

                    "description_order": {
                        "type": "string",
                        "description": 'Комментарий к заказу'
                    },

                    # Данные о доставке
                    "delivery": {
                        "type": "boolean",
                        "description": "Тип заказа: true для доставки или false для самовывоза."
                    },
                    "delivery_address": {
                        "type": "string",
                        "description": "Адрес доставки (обязателен для delivery = true (доставка), если false (самовывоз) то должен быть пустым)."
                    },
                    "delivery_street": {
                        "type": "string",
                        "description": "Обязательно определи названии улицы для доставки из адреса доставки (если delivery_address не пустой) (если delivery = true (доставка) то обязательно, если delivery = false (самовывоз), то должен быть пустым)."
                    },
                    "delivery_house": {
                        "type": "string",
                        "description": "Обязательно определи номер дома для доставки из адреса доставки (если delivery_address не пустой) (если delivery = true (доставка) то обязательно, если delivery = false (самовывоз), то должен быть пустым)."
                    },
                    "delivery_apartment": {
                        "type": "string",
                        "description": "Обязательно определи номер квартиры для доставки из адреса доставки (если в delivery_address есть номер квартиры) (если delivery = true (доставка) то обязательно, если delivery = false (самовывоз), то должен быть пустым)."
                    },
                    "delivery_comments": {
                        "type": "string",
                        "description": "Узнай у пользователя нужно ли добавить коментарий к доставке (обязателен для delivery = true (доставка), если false (самовывоз), то должен быть пустым)."
                    },
                    "delivery_contact": {
                        "type": "string",
                        "description": "Имя получателя заказа - узнай у пользователь для кого заказ (обязателен для delivery = true (доставка), если false (самовывоз), то должен быть пустым)."
                    },
                    "delivery_phone": {
                        "type": "string",
                        "description": "Номер телефона получателя заказа - узнай у пользователя нужно ли связаться с получателем или при доставке связываться с пользователем(обязателен для delivery = true (доставка), если false (самовывоз), то должен быть пустым)."
                    },
                    "delivery_datetime": {
                        "type": "string",
                        "description": "Дата и время доставки - в какой день и время должен быть готов заказ, формируй в формате datetime."
                    },

                    # Данные о клиенте
                    "total_cost": {
                        "type": "number",
                        "description": "Общая стоимость заказа (стоимость букета плюс доп. продукты или просто стоимость букета, если дополнительный продукт отсутствует)"
                    },
                    "user_name": {
                        "type": "string",
                        "description": "Имя клиента - заказчика"
                    },
                    "user_phone": {
                        "type": "string",
                        "description": "Телефон клиента - заказчика"
                    },
                    "user_instagram": {
                        "type": "string",
                        "description": "Если общая стоимость заказа (total_cost) свыше 15 000 тенге, то нужно узнать Instagram клиента для участия в конкурсе, если общая стоимость заказа (total_cost) ниже 15 000 тенге или клиент отказывается от участия в конкурсе, то оставь пустым ''"
                    },
                    "user_gender": {
                        "type": "string",
                        "description": "Определи по имени пользователя его пол: укажи 'male' если пол мужской, укажи 'female' если пол женский, укажи 'other' если не удалось определить пол."
                    }
                },
                "required": [
                    "bouquet_name",
                    "bouquet_quantity",
                    "bouquet_price",
                    "variant_bouquet_title",
                    "variant_bouquet_data",

                    "additional_product_name",
                    "additional_product_quantity",
                    "additional_product_price",

                    "description_order",
                    "delivery",
                    "delivery_address",
                    "delivery_street",
                    "delivery_house",
                    "delivery_apartment",
                    "delivery_comments",
                    "delivery_contact",
                    "delivery_phone",
                    "delivery_datetime",
                    
                    "total_cost",
                    "user_name",
                    "user_phone",
                    "user_gender",
                    "user_instagram"
                ]
            }
        }
    }
]