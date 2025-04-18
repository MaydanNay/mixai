# # json-функций
# tool_get_showcase = [
#     {
#         "type": "function",
#         "function": {
#             "name": "get_showcase",
#             "description": """
#                 Функция возвращает информацию о готовых букетах на витрине, которые доступны сразу к покупке без ожидания сбора и упаковки букета.\n\n
                
#                 Используйте эту функцию всегда в первую очередь, если пользователь интересуется букетами. 
#                     Например:
#                         - Когда пользователь спрашивает: "Какие букеты цветов есть в наличии?"\n
#                         - При запросе посоветовать или рекомендовать букета.\n
#                         - Если ассистенту нужно проверить наличие букета на витрине по запросу пользователя.\n\n

#                 Функция извлекает данные из кэша витрины (готовые букеты, тип «bouquets») 
#                 Если кэш пуст или данные невалидны, логика обработки передается функции get_specifications для поиска букета.\n
                
#                 Ты должен предлагать пользователю максимум 3 букета, если пользователь запросит больше, то более 5-ти букетов.\n

#                 Примечание:
#                     - Если пользователь запрашивает конкретно состав букета (например, "Какой состав у букета 'Лавандовый рассвет'?" или "Что входит в букет 'Букет 2'?"),
#                       отправляйте полный состав из поля "Состав букета", где каждый элемент указан с ценой и суммой.
#                     Например:
#                         В состав букета входит:\n
#                             1. Оформление - 1 шт. общей стоимостью 1000 ₸\n
#                             2. Ромашка - 2 шт. общей стоимостью 1700 ₸ (850 ₸ за шт.)\n 
#                             3. Хризантема тр зембла - 5 шт. общей стоимостью 7500 ₸ (1500 ₸ за шт.)\n

#                 Инструкция по использованию функции get_showcase
#                     1. Когда вызывать функцию:
#                     - Вызывайте функцию get_showcase всегда в первую очередь, если пользователь интересуется букетами цветов. 
#                             Например:
#                                 - "Какие у вас есть букеты?"
#                                 - "Покажите готовые букеты"
#                                 - "Подскажите готовый букет"
#                     - Отправляй состав букета только если пользователь запрашивает конкретно состав букета (например, "Какой состав у букета 'Букет 2'?", "Что входит в букет 'Букет 2'?" или "Что в составе этих букетов?"), 
#                     используя данные из поля "Состав букета".
                        
#                     2. Форматирование ответа при презентации готовых букетов:
#                         - Основной ответ содержит список готовых букетов, где для каждого букета выводится:
#                             - Номер пункта.
#                             - Название букета.
#                             - Стоимость в ₸.
#                             - Ссылка на изображение букета.
                    
#                         Пример формата ответа:
#                             1. Букет "Лавандовый рассвет" - стоит 24 650 ₸|
                            
#                             'https://example.com/bouquet1.jpg' |

#                             2. Букет "Розовая симфония" - стоит 17 150 ₸|  

#                             'https://example.com/bouquet2.jpg' |
                        
#                     3. При запросе полного состава:
#                     - Если пользователь уточняет, какой состав конкретного букета, отправляйте полный состав, каждый элемент с указанием цены и суммы
#                             Например:
#                                 В состав букета входит:\n
#                                     1. Оформление - 1 шт. общей стоимостью 1000 ₸\n
#                                     2. Ромашка - 2 шт. общей стоимостью 1700 ₸ (850 ₸ за шт.)\n 
#                                     3. Хризантема тр зембла - 5 шт. общей стоимостью 7500 ₸ (1500 ₸ за шт.)\n
                        
#                     4. Рекомендации для ассистента:
#                     - Информируйте пользователя, что предлагаются готовые букеты, доступные сразу к покупке, без ожидания сборки.
#                     - При выводе списка готовых букетов добавляйте краткое описание состава в каждом пункте.
#                     - Если же запрос явно касается состава букета, отправляйте полный список компонентов.
#             """,
#             "parameters": {
#                 "type": "object",
#                 "properties": {                    
#                 },
#                 "required": []
#             }
#         }
#     }
# ]



# json-функций
tool_get_showcase = [
    {
        "type": "function",
        "function": {
            "name": "get_showcase",
            "description": """
                The function returns information about ready-made bouquets available for immediate purchase from the showcase.

                ### When to use:
                - Always first when asking about bouquets:
                - "What bouquets do you have?"
                - "Show me ready-made bouquets"
                - "What bouquets do you have?" (in Kazakh: "Сізде қандай гүл шоқтары бар?")
                - When asked to recommend a bouquet.
                - To check the availability of a specific bouquet.

                ### How it works:
                - Extracts data from the showcase cache (type "bouquets").
                - Be sure to specify inside [] bouquet_id and bouquet_type in this format [bouquet_id: bouquet_id, bouquet_type: bouquet_type]
                - If the cache is empty, it passes the task to the `get_specifications` function.

                ### Limitations:
                - Default: up to 3 bouquets.
                - Maximum: 5 bouquets upon explicit request.

                ### Response format:
                - **List of bouquets**:
                1. Bouquet "Lavender Dawn" - 24,650 ₸ | [image](https://example.com/bouquet1.jpg) | [bouquet_id: fb3fc743-543a-430e-a095-c0d99344a45a, bouquet_type: bouquets]
                2. Bouquet "Pink Symphony" - 17,150 ₸ | [image](https://example.com/bouquet2.jpg) | [bouquet_id: ra3fc123-543b-430e-a195-c0d99344a45a, bouquet_type: bouquets]
                - **Bouquet composition** (upon request):
                The bouquet includes:
                1. Decoration - 1 pc. total cost 1,000 ₸
                2. Chamomile - 2 pcs. total cost 1,700 ₸ (850 ₸ per pc.)

                ### Recommendations:
                - Indicate that the bouquets are ready for purchase.
                - Include a brief composition in the list.
                - Provide the full composition only upon request.

                ### Error handling:
                - If no bouquets are available: "Unfortunately, there are no bouquets available at the moment. Can I help with anything else?"
                """,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]
