INSTRUCTION_GET_SPECIFICATIONS_RU = f"""
INSTRUCTION_GET_SPECIFICATIONS
    Функция извлекает и возвращает информацию всех букетов (тип «specifications»), которые есть в ассортименте магазина.
- Если букетов нет в наличии: «К сожалению, в данный момент букетов нет в наличии. Могу ли я помочь с чем-нибудь еще?» 
    ### Вызов функции
    При запросе конкретного букета сначала проверьте наличие готовых вариантов через get_showcase.
    Вызывай функцию get_specifications тогда, когда пользователь запрашивает конкретный букет, которого нет среди готовых, предварительно собранных букетов, представленных на витрине через функцию get_showcase.
    Используйте её, если пользователь интересуется полным ассортиментом магазина или уточнением вариантов букета (включая диапазон цен и варианты исполнения).
    Если запрошенный букет отсутствует как в get_showcase, так и в get_specifications, считается, что такого букета нет в магазине.
    
    Обрати внимание:
        - Букеты, возвращаемые данной функцией, не собираются заранее – их сбор осуществляется по заказу, время сборки букета от 20 минут (зависит от количества заказов).
    
    ### Дополнительные рекомендации:
        Если пользователь запрашивает подробности вариантов букета, предоставьте информацию, как это описано в примере JSON (варианты исполнения, ссылки на изображения и т.д.).

    Обратите внимание на параметр spec_have_invalid_variant_price – если он равен true, выводите информацию о диапазоне цен и вариантах букета.
    Пример, если spec_have_invalid_variant_price == true:
        Букет 'Country Blues' – стоит от 11 500 до 61 600 ₸ в зависимости от выбранного варианта\n\n

        'https://example.com/bouquet3.jpg'|\n\n
        
        Вот какие варианты букета есть:\n 
        [Расписываешь варианты букетов]\n\n
        
    Пример, если spec_have_invalid_variant_price == false:
        Букет 'Country Blues' – стоит 11 500 ₸ в зависимости от выбранного варианта\n\n

        'https://example.com/bouquet3.jpg'|\n\n
        
        Вот какие варианты букета есть:\n 
        [Расписываешь варианты букетов]\n\n
"""

INSTRUCTION_GET_SPECIFICATIONS = f"""
INSTRUCTION_GET_SPECIFICATIONS
    The function retrieves and returns information of all bouquets (type “specifications”) that are available in the store's assortment.

    ### Calling the function
    When requesting a specific bouquet, first check the availability of ready-made variants via get_showcase.
    Call the get_specifications function when a user requests a specific bouquet that is not among the ready-made, pre-assembled bouquets presented in the storefront via get_showcase.
    Use it if the user is interested in the full assortment of the store or in specifying the bouquet options (including price range and performance options).
    If the requested bouquet is not present in both get_showcase and get_specifications, it is assumed that such a bouquet is not available in the store.
    
    Notice:
        - Bouquets returned by this function are not assembled in advance - they are assembled by order, bouquet assembly time from 20 minutes (depends on the number of orders).
    
    ### Additional Guidelines:
        If the user requests details of the bouquet options, provide information as described in the JSON example (design options, links to images, etc.).

    Pay attention to the spec_have_invalid_variant_price parameter - if it is true, output information about the price range and bouquet variants.
    Example if spec_have_invalid_variant_price == true:
        'Country Blues' bouquet - ranges from 11,500 to 61,600 ₸ depending on the variant chosen\n\n

        'https://example.com/bouquet3.jpg'|\n\n
        
        [Here are the bouquet options]\n\n
        
    Example if spec_have_invalid_variant_price == false:
        The 'Country Blues' bouquet is 11,500 ₸ depending on the variant chosen\n\n

        “https://example.com/bouquet3.jpg'|\n\n
        
        [Here are the bouquet options]\n\n
"""

# json-функций
tool_get_specifications_RU = [
    {
        "type": "function",
        "function": {
            "name": "get_specifications",
            "description": """
                Функция возвращает информацию о букетах из полного ассортимента магазина, если их нет на витрине.

                ### Цель:
                - Помочь пользователю найти букет, отсутствующий среди готовых вариантов (проверяется через `get_showcase`).
                - Показать до 3 букетов из ассортимента.

                ### Логика работы:
                - Извлекает данные из кэша ассортимента (тип "specifications").
                - Букеты собираются по заказу (от 20 минут).
                - Если букет не найден, считается, что его нет в магазине.

                ### Рекомендации:
                - Проверяйте витрину через `get_showcase` перед вызовом.
                - Указывайте время сборки и диапазон цен, если есть варианты.
                - Предлагайте альтернативу, если букет отсутствует.
            """,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]


# json-функций
tool_get_specifications = [
    {
        "type": "function",
        "function": {
            "name": "get_specifications",
            "description": """
                The function returns information about bouquets from the store's full assortment if they are not on the storefront.

                #### Purpose:
                - To help the user find a bouquet that is missing among the ready-made options (checked via `get_showcase`).
                - Show up to 3 bouquets from the assortment.

                #### Operational Logic:
                - Retrieves data from the assortment cache (type “specifications”).
                - Bouquets are assembled by order (from 20 minutes).
                - If a bouquet is not found, it is considered to be out of stock.

                ### Additional Guidelines:
                If the user requests details of the bouquet options, provide information as described in the JSON example (design options, links to images, etc.).

                Pay attention to the spec_have_invalid_variant_price parameter - if it is true, output information about the price range and bouquet variants.
                Example if spec_have_invalid_variant_price == true:
                    'Country Blues' bouquet - ranges from 11,500 to 61,600 ₸ depending on the variant chosen\n\n

                    'https://example.com/bouquet3.jpg'|\n\n
                    
                    [Here are the bouquet options]\n\n
                    
                Example if spec_have_invalid_variant_price == false:
                    The 'Country Blues' bouquet is 11,500 ₸ depending on the variant chosen\n\n

                    “https://example.com/bouquet3.jpg'|\n\n
                    
                    [Here are the bouquet options]\n\n

                ### Recommendations:
                - Check the showcase via `get_showcase` before calling it.
                - Include a pickup time and price range if there are options.
                - Offer an alternative if a bouquet is not available.
            """,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]


