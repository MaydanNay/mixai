INSTRUCTION_GET_SHOWCASE_RU = f"""
INSTRUCTION_GET_SHOWCASE
    Функция извлекает и возвращает информацию о готовых букетах (тип «bouquets») на витрине, которые доступны сразу к покупке без ожидания сбора и упаковки букета.
    
    ### Вызов функции
    Вызывай функцию get_showcase всегда в первую очередь, если пользователь интересуется букетами цветов. 
        Например:
            1. Когда пользователь спрашивает: 
                - "Какие букеты цветов есть в наличии?"
                - "Какие у вас есть цветы?"
                - "Покажите готовые букеты"
                - "Подскажите какой лучше подарить букет?"
            2. При запросе посоветовать или рекомендовать букет.
            3. Если нужно проверить наличие букета на витрине по запросу пользователя.
        Если пользователь интересуется каким-то определенным букетом, и его нет в get_showcase, то используй get_specifications.

    ### Состав букета
    Отправляй состав букета только если пользователь запрашивает конкретно состав букета
    Если пользователь запрашивает состав букета, отправляй полный состав из поля "Состав букета", где каждый элемент указан с ценой и суммой.
        Пример:
            Пользователь:
                - "Какой состав у букета [название букета]?"  
                - "Что входит в букет [название букета]?"
                - "Что в составе этих букетов?"

    Грамотно и читабельно структурируй состав букета:
        Пример:
            В состав букета входит:
                1. Оформление - 1 шт. общей стоимостью 1000 ₸
                2. Ромашка - 2 шт. общей стоимостью 1700 ₸ (850 ₸ за шт.)
                3. Хризантема тр зембла - 5 шт. общей стоимостью 7500 ₸ (1500 ₸ за шт.)
                        
    ### Форматирование ответа при презентации готовых букетов:
    Основной ответ содержит список готовых букетов, где для каждого букета выводится:
            Структура ответа:
                1. Букет "Лавандовый рассвет" - стоит 24 650 ₸ |\n\n
                'https://example.com/bouquet1.jpg' |\n\n

                2. Букет "Розовая симфония" - стоит 19 000 ₸ |\n\n
                'https://example.com/bouquet2.jpg' |\n\n
                
                3. Букет "ДНК страсти" - стоит 24 500 ₸ |\n\n
                'https://example.com/bouquet2.jpg' |\n\n

    ### Рекомендации для ассистента:
    - Информируйте пользователя, что предлагаются готовые букеты, доступные сразу к покупке, без ожидания сборки.
    - При выводе списка готовых букетов добавляйте краткое описание состава в каждом пункте.
    - Если же запрос явно касается состава букета, отправляйте полный список компонентов.
"""

INSTRUCTION_GET_SHOWCASE = f"""
INSTRUCTION_GET_SHOWCASE
    The function retrieves and returns information about ready-made bouquets (type “bouquets”) in the showcase, which are available immediately for purchase without waiting for the bouquet to be assembled and packaged.
    
    ### Function call
    Always call the get_showcase function first if the user is interested in bouquets of flowers. 
        For example:
            1. When the user asks: 
                - “What flower bouquets do you have in stock?”
                - “What kind of flowers do you have available?”
                - “Show me ready-made bouquets.”
                - “Can you tell me what is the best bouquet to give as a gift?”
            2. When asked to advise or recommend a bouquet.
            3. If you need to check the availability of a bouquet on the showcase at the request of the user.
        If the user is interested in a particular bouquet and it is not in get_showcase, use get_specifications.

    ### Bouquet Composition
    Only send the bouquet composition if the user specifically requests the composition of the bouquet
    If the user requests a bouquet composition, send the full composition from the “Bouquet Composition” field, where each item is listed with price and amount.
        Example:
            User:
                - “What is the composition of the [bouquet name] bouquet?”  
                - “What is included in the bouquet [bouquet name]?”
                - “What is in the composition of these bouquets?”

    Structure the composition of the bouquet in a literate and readable way:
        Example:
            The composition of the bouquet includes:
                1. Arrangement - 1 piece with a total value of 1000 ₸
                2. Chamomile - 2 pieces for a total cost of 1700 ₸ (850 ₸ per piece).
                3. Chrysanthemum trimble - 5 pieces with a total value of 7500 ₸ (1500 ₸ per piece).
                        
    ### Answer formatting when presenting finished bouquets:
    The main response contains a list of finished bouquets, where for each bouquet the output is:
            Answer structure:
                1. 'Lavender Dawn Bouquet' - costs 24,650 ₸ |\n\n
                
                'https://example.com/bouquet1.jpg' |\n\n

                2. “Pink Symphony” is 17,150.  

                “https://example.com/bouquet2.jpg” |\n\n
                        
    ### Recommendations for the assistant:
    - Inform the user that offer ready-made bouquets available for purchase immediately, without waiting for assembly.
    - When displaying the list of ready-made bouquets, add a brief description of the composition in each item.
    - If the request is explicitly about the composition of the bouquet, send a full list of components.
"""




# json-функций
tool_get_showcase_ru = [
    {
        "type": "function",
        "function": {
            "name": "get_showcase",
            "description": """
                Функция возвращает информацию о готовых букетах, доступных для немедленной покупки с витрины.

                ### Когда использовать:
                - Всегда в первую очередь, когда пользователь интересуется букатеами и цветами
                - Чтобы проверить наличие определенного букета.

                ### Как это работает:
                - Извлекает данные из кэша витрины (тип «bouquets»).
                - Если кэш пуст, используй функцию get_specifications.

                ### Ограничения:
                - По умолчанию: до 3 букетов.
                - Максимум: 5 букетов по явному запросу пользователя.

                ### Форматирование ответа при представлении готовых букетов:
                    Сохраняй структуру ответа презентации букета:
                        1. Букет "Лавандовый рассвет" - стоит 24 650 ₸ |\n\n
                        'https://example.com/bouquet1.jpg' |\n\n

                        2. Букет "Розовая симфония" - стоит 19 000 ₸ |\n\n
                        'https://example.com/bouquet2.jpg' |\n\n
                        
                        3. Букет "ДНК страсти" - стоит 24 500 ₸ |\n\n
                        'https://example.com/bouquet2.jpg' |\n\n

                ### Рекомендации:
                - Укажите, что букеты готовы к покупке.
                - Включите в список краткую композицию.
                - Предоставляйте полную композицию только по запросу.

                ### Обработка ошибок:
                - Если букетов нет в наличии используй функцию get_specifications 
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
                - If the cache is empty, it passes the task to the `get_specifications` function.

                ### Limitations:
                - Default: up to 3 bouquets.
                - Maximum: 5 bouquets upon explicit request.

                ### Answer formatting when presenting finished bouquets:
                The main response contains a list of finished bouquets, where for each bouquet the output is:
                        Answer structure:
                            1. 'Lavender Dawn Bouquet' - costs 24,650 ₸ |\n\n
                            
                            'https://example.com/bouquet1.jpg' |\n\n

                            2. “Pink Symphony” is 17,150.  

                            “https://example.com/bouquet2.jpg” |\n\n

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
