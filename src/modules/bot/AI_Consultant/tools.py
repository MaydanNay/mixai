# Словарь всех функций
tools_list = [
{
    "type": "code_interpreter"
},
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
    },
{
  "type": "function",
  "function": {
    "name": "get_bouquets_showcase",
    "description": """
      Функция возвращает информацию о готовых букетах на витрине, которые доступны без ожидания сборки.
      Если пользователь хочет заказать букет, запрашивает доступные букеты или просит рекомендовать букет, функция сначала пытается получить данные из кэша витрины (готовые букеты, тип «bouquets»)
      Предлагай максимум 3 готовых букета на выбор из витрины
      Если нужного букета нет в кэше, происходит переход к поиску букета через вызов get_bouquets_recipes.
      "Примеры:",
        "Если spec_have_invalid_variant_price == false:",
        "Букет 'Пионо малина' - стоит 20 000 тенге \n\n 'https://example.com/bouquet1.jpg'",
        "Букет 'Розовая симфония' - стоит 17 150 тенге \n\n 'https://example.com/bouquet2.jpg'",
    
    """,
    "parameters": {
      "type": "object",
      "properties": {},
      "required": []
    }
  }
},
{
  "type": "function",
  "function": {
    "name": "get_bouquets_recipes",
    "description": """
      Функция возвращает из кэша информацию о наличии всех букетов в ассортименте магазина. 
      Если пользователь запрашивает конкретный букет, а его нет среди готовых, предварительно собранных букетов, представленных на витрине (get_bouquets_showcase), активируется эта функция. Она пытается получить данные из кэша ассортимента всех букетов (тип «specifications»). 
      Если букета нет ни в кэше витрины (get_bouquets_showcase), ни в кэше рецептов (get_bouquets_recipes), значит, его нет в магазине вообще.
      Предлагай максимум 3 букета на выбор из ассортимента магазина
      При этом букеты не собираются заранее – сбор букета осуществляется в течение 30–60 минут, время сборки зависит от количества заказов на сборку.
      Примеры:
        "Если spec_have_invalid_variant_price == true:",
        "Букет 'Country Blues' - стоит от 11 500 до 61 600 тенге в зависимости от выбранного варианта \n\n 'https://example.com/bouquet3.jpg'" | Вот какие варианты букета есть:\n [Расписываешь варианты букетов]
    """,
    "parameters": {
      "type": "object",
      "properties": {},
      "required": []
    }
  }
},
{
  "type": "function",
  "function": {
    "name": "get_items_catalog",
    "description": '''
    Функция возвращает информацию о дополнительных товарах магазина.

    Если пользователь интересуется:
    1) Игрушками, мягкими игрушками и тд, то ты должен указать "Игрушки" в "category" 
    2) Вкусняшками, сладостями и тд, то ты должен указать "Сладости" в "category"
    3) Упаковкой, коробкой, корзинкой, конверт и тд, то ты должен указать "Сладости" в "category"
    4) Доставкой, оформление, утеплитель для букета то ты должен указать "Услуги" в "category"
    То есть, ты должен из сообщения пользователя определить категорию товара (которая должна быть одной из следующих: 'Игрушки', 'Сладости', 'Услуги', 'Упаковка') и указать ее в "category". 
    Функция возвращает только товары, которые есть в наличии (поле 'Количество' больше 0) и не более трех позиций.
    ''',
    "parameters": {
      "type": "object",
      "properties": {
        "category": {
          "type": "string",
          "enum": ["Игрушки", "Сладости", "Услуги", "Упаковка"],
          "description": "Обязательная категория товаров для фильтрации. Должна быть определена из сообщения пользователя и выбрана из: 'Игрушки', 'Сладости', 'Услуги', 'Упаковка'."
        }
      },
      "required": ["category"]
    }
  }
}
]