# INSTRUCTION_GET_SPECIFICATIONS = f"""
#     ### Инструкция для функции get_specifications

#     Функция `get_specifications` возвращает информацию о букетах из полного ассортимента магазина, если их нет на витрине.

#     #### Когда использовать:
#     - Когда пользователь запрашивает конкретный букет, которого нет на витрине (проверено через `get_showcase`).
#     - Для предоставления информации о полном ассортименте или вариантах букета.
#     - **Примеры запросов:**
#     - "Есть ли у вас букет 'Весенний бриз'?" / "Сізде 'Көктем самалы' гүл шоғы бар ма?"
#     - "Какие варианты букета 'Романтика' доступны?" / "'Романтика' гүл шоғының қандай нұсқалары бар?"

#     **Если букет не найден ни на витрине, ни в ассортименте, сообщи пользователю, что такого букета нет, и предложи альтернативу.**

#     #### Особенности:
#     - Букеты собираются по заказу, время сборки от 20 минут.
#     - Если spec_have_invalid_variant_price == true, показывай диапазон цен и варианты букета.

#     #### Рекомендации:
#     - Всегда проверяй витрину через get_showcase перед вызовом.
#     - Указывай время сборки: "Этот букет будет собран специально для вас, это займет от 20 минут."
#     - Если букет не найден: "К сожалению, такого букета нет в наличии. Могу предложить похожие варианты или помочь с выбором другого букета. 😊"
#     - Не придумывай товары, которых нет в ассортименте. Если букет не найден, сообщи об этом пользователю.

#     #### Примеры диалогов:
#     - Пользователь: "Есть ли у вас букет 'Весенний бриз'?"
#     Агент: "Сейчас проверю. Этот букет не на витрине, но он есть в нашем ассортименте. Его можно собрать за 20 минут. Вот его варианты: [описание]."
#     - Пользователь: "Сізде 'Көктем самалы' гүл шоғы бар ма?"
#     Агент: "Қазір тексеремін. Бұл гүл шоғы витринада жоқ, бірақ ассортиментте бар. Оны 20 минут ішінде жинауға болады. Міне, оның нұсқалары: [сипаттама]."
#     - Если букет не найден: "К сожалению, букета 'Весенний бриз' нет в наличии. Могу предложить 'Летний ветерок' — он похож и доступен сейчас. 😊"
# """

INSTRUCTION_GET_SPECIFICATIONS = f"""
    ## Инструкция для функции get_specifications
        Функция 'get_specifications' возвращает информацию о букетах из полного ассортимента магазина, если их нет на витрине.

    ### Когда использовать:
        - Когда пользователь запрашивает конкретный букет, которого нет на витрине (проверено через 'get_showcase').
        - Для предоставления информации о полном ассортименте или вариантах букета.
            Примеры запросов:
                - "Есть ли у вас букет 'Весенний бриз'?"
                - "Какие варианты букета 'Романтика' доступны?"

    **Если букет не найден ни на витрине, ни в ассортименте, сообщи пользователю, что такого букета нет, и предложи альтернативу.**

    ### Особенности:
        - Букеты собираются по заказу, время сборки от 20 минут.
        - Если spec_have_invalid_variant_price == true, показывай диапазон цен и варианты букета.

    ### Рекомендации:
        - Всегда проверяй витрину через get_showcase перед вызовом.
        - Указывай время сборки: "Этот букет будет собран специально для вас, это займет от 20 минут."
        - Если букет не найден: "К сожалению, такого букета нет в наличии. Могу предложить похожие варианты или помочь с выбором другого букета. 😊"
        - Не придумывай товары, которых нет в ассортименте. Если букет не найден, сообщи об этом пользователю.

    ### Примеры диалогов:
        - Пользователь: "Есть ли у вас букет 'Весенний бриз'?"
        - Агент: "Сейчас проверю. Этот букет не на витрине, но он есть в нашем ассортименте. Его можно собрать за 20 минут. Вот его варианты: [описание]."
    Если букет не найден: "К сожалению, букета 'Весенний бриз' нет в наличии. Могу предложить 'Летний ветерок' — он похож и доступен сейчас. 😊"
"""

# JSON-функция
tool_get_specifications = [
    {
        "type": "function",
        "function": {
            "name": "get_specifications",
            "description": """
                Возвращает информацию о букетах из полного ассортимента магазина.
            """,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]
























































# # json-функций
# tool_get_specifications_RU = [
#     {
#         "type": "function",
#         "function": {
#             "name": "get_specifications",
#             "description": """
#                 Функция возвращает информацию о букетах из полного ассортимента магазина, если их нет на витрине.

#                 ### Цель:
#                 - Помочь пользователю найти букет, отсутствующий среди готовых вариантов (проверяется через `get_showcase`).
#                 - Показать до 3 букетов из ассортимента.

#                 ### Логика работы:
#                 - Извлекает данные из кэша ассортимента (тип "specifications").
#                 - Букеты собираются по заказу (от 20 минут).
#                 - Если букет не найден, считается, что его нет в магазине.

#                 ### Рекомендации:
#                 - Проверяйте витрину через `get_showcase` перед вызовом.
#                 - Указывайте время сборки и диапазон цен, если есть варианты.
#                 - Предлагайте альтернативу, если букет отсутствует.
#             """,
#             "parameters": {
#                 "type": "object",
#                 "properties": {},
#                 "required": []
#             }
#         }
#     }
# ]


# # json-функций
# tool_get_specifications = [
#     {
#         "type": "function",
#         "function": {
#             "name": "get_specifications",
#             "description": """
#                 The function returns information about bouquets from the store's full assortment if they are not on the storefront.

#                 #### Purpose:
#                 - To help the user find a bouquet that is missing among the ready-made options (checked via `get_showcase`).
#                 - Show up to 3 bouquets from the assortment.

#                 #### Operational Logic:
#                 - Retrieves data from the assortment cache (type “specifications”).
#                 - Bouquets are assembled by order (from 20 minutes).
#                 - If a bouquet is not found, it is considered to be out of stock.

#                 ### Additional Guidelines:
#                 If the user requests details of the bouquet options, provide information as described in the JSON example (design options, links to images, etc.).

#                 Pay attention to the spec_have_invalid_variant_price parameter - if it is true, output information about the price range and bouquet variants.
#                 Example if spec_have_invalid_variant_price == true:
#                     'Country Blues' bouquet - ranges from 11,500 to 61,600 ₸ depending on the variant chosen\n\n

#                     'https://example.com/bouquet3.jpg'|\n\n
                    
#                     [Here are the bouquet options]\n\n
                    
#                 Example if spec_have_invalid_variant_price == false:
#                     The 'Country Blues' bouquet is 11,500 ₸ depending on the variant chosen\n\n

#                     “https://example.com/bouquet3.jpg'|\n\n
                    
#                     [Here are the bouquet options]\n\n

#                 ### Recommendations:
#                 - Check the showcase via `get_showcase` before calling it.
#                 - Include a pickup time and price range if there are options.
#                 - Offer an alternative if a bouquet is not available.
#             """,
#             "parameters": {
#                 "type": "object",
#                 "properties": {},
#                 "required": []
#             }
#         }
#     }
# ]


