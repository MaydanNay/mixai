instruction_get_showcase = f"""
    Функция извлекает и возвращает информацию о готовых букетах (тип «bouquets») на витрине, которые доступны сразу к покупке без ожидания сбора и упаковки букета.
    
    ## Вызов функции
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
                        
    ## Форматирование ответа при презентации готовых букетов:
    Основной ответ содержит список готовых букетов, где для каждого букета выводится:
        - Номер пункта.
        - Название букета.
        - Стоимость в ₸.
        - Ссылка на изображение букета.
                    
            Пример:
                1. Букет "Лавандовый рассвет" - стоит 24 650 ₸ |\n\n
                
                'https://example.com/bouquet1.jpg' |\n\n

                2. Букет "Розовая симфония" - стоит 17 150 ₸ |\n\n  

                'https://example.com/bouquet2.jpg' |\n\n
                        
    ## Рекомендации для ассистента:
    - Информируйте пользователя, что предлагаются готовые букеты, доступные сразу к покупке, без ожидания сборки.
    - При выводе списка готовых букетов добавляйте краткое описание состава в каждом пункте.
    - Если же запрос явно касается состава букета, отправляйте полный список компонентов.
"""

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
