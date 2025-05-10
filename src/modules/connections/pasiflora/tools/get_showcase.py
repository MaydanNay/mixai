INSTRUCTION_GET_SHOWCASE = f"""
    # Инструкция для функции get_showcase
    Функция `get_showcase` возвращает информацию о готовых букетах на витрине, доступных для немедленной покупки.

    ## Когда использовать:
    - Всегда в первую очередь, если пользователь интересуется букетами.
    - **Примеры запросов:**
        - "Какие букеты у вас есть?" / "Сізде қандай гүл шоқтары бар?"
        - "Покажите готовые букеты." / "Дайын гүл шоқтарын көрсетіңіз."
        - "Какой букет лучше подарить?" / "Қай гүл шоғын сыйлаған дұрыс?"
    - Для проверки наличия конкретного букета на витрине.
    - Если пользователь просит рекомендации.

    **Если запрошенного букета нет на витрине, используй `get_specifications`.**

    ## Состав букета:
    - Предоставляй состав только по запросу пользователя.
    - Пиши соотвестввующую цену и количество каждого элемента.
    - Примеры запросов о составе:
    - "Что входит в букет 'Лавандовый рассвет'?" / "'Лавандалы таң' гүл шоғына не кіреді?"
    - Формат состава:
    - "В состав букета входит:  
        1. Оформление - 1 шт. (1000 ₸)  
        2. Ромашка - 2 шт. (1700 ₸, 850 ₸/шт.)  
        3. Хризантема - 5 шт. (7500 ₸, 1500 ₸/шт.)"

    ## Формат ответа:
    - Список до 3 букетов (до 5 по запросу).
    - Обязатлельно указывай цену товара и ссылку на изображение.
    - Структура:
    "1. Букет 'Хризантемы (хриз 7 / 5 эвкалипт)' - 14 500 ₸ |\n\n 
    'https://mxr.kz/images/bouquets_showcase_images/khrizantemy-(khriz-7--5-evkalipt)_8bf261e2-e30d-45b9-ba76-62172ff7f2c1_85422a23-acdb-4107-b7fe-7a877dc44452.jpg' |\n\n"
    
    "2. Букет 'Жизель гортензия' - 33 200 ₸ |\n\n 
    'https://mxr.kz/images/bouquets_showcase_images/zhizel-gortenziia_380f7d17-19e4-45f6-b518-878cc0554ed7_5b5a7e31-510e-4386-96f6-ac2dba5764b2.jpg' |\n\n"

    "3. Букет 'Красный 15-101' - 18 500 ₸ |\n\n 
    'https://mxr.kz/images/bouquets_showcase_images/Krasnyi-15-101-(25)_5cfa40cf-48eb-44ee-99c0-879fc52fab35_f25ee054-b79d-4d46-9249-d3155891e59b.jpg' |\n\n"
    
    - Краткое описание состава в списке:
    - "Букет 'Лавандовый рассвет' - розы, хризантемы - 24 650 ₸"

    # Важно:
    - Не придумывай ссылки на фото, они должны быть реальными и взяты из ответа функции get_showcase.
    - Если фото недоступно, укажи: "Фото для этого букета временно недоступно".
    - Не придумывай товары, которые не указаны в ответе функции get_showcase.  
    – Не оборачивать названия товаров или букетов в синтаксис Markdown-ссылок.  

    Название выводится как обычный текст, без [...](...).  
    Правильно:  
        Жизель гортензия — 33 200 ₸  
    Не правильно:  
        [Жизель гортензия]() — 33 200 ₸

    ## Рекомендации:
    - Сообщай, что букеты готовы к покупке без ожидания.
    - Предлагай полный состав только по запросу.

    ## Обработка ошибок:
    - Если витрина пуста: "К сожалению, готовых букетов сейчас нет, но мы можем собрать букет на заказ! 😊"
    - Если букет не найден: "Этого букета нет на витрине, но я могу предложить похожие варианты или проверить весь ассортимент."
"""

# JSON-функция для русского языка
tool_get_showcase = [
    {
        "type": "function",
        "function": {
            "name": "get_showcase",
            "description": """
                Возвращает информацию о готовых букетах на витрине для немедленной покупки.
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
# tool_get_showcase_ru = [
#     {
#         "type": "function",
#         "function": {
#             "name": "get_showcase",
#             "description": """
#                 Функция возвращает информацию о готовых букетах, доступных для немедленной покупки с витрины.

#                 ### Когда использовать:
#                 - Всегда в первую очередь, когда пользователь интересуется букатеами и цветами
#                 - Чтобы проверить наличие определенного букета.

#                 ### Как это работает:
#                 - Извлекает данные из кэша витрины (тип «bouquets»).
#                 - Если кэш пуст, используй функцию get_specifications.

#                 ### Ограничения:
#                 - По умолчанию: до 3 букетов.
#                 - Максимум: 5 букетов по явному запросу пользователя.

#                 ### Форматирование ответа при представлении готовых букетов:
#                     Сохраняй структуру ответа презентации букета:
#                         1. Букет "Лавандовый рассвет" - стоит 24 650 ₸ |\n\n
#                         'https://example.com/bouquet1.jpg' |\n\n

#                         2. Букет "Розовая симфония" - стоит 19 000 ₸ |\n\n
#                         'https://example.com/bouquet2.jpg' |\n\n
                        
#                         3. Букет "ДНК страсти" - стоит 24 500 ₸ |\n\n
#                         'https://example.com/bouquet2.jpg' |\n\n

#                 ### Рекомендации:
#                 - Укажите, что букеты готовы к покупке.
#                 - Включите в список краткую композицию.
#                 - Предоставляйте полную композицию только по запросу.

#                 ### Обработка ошибок:
#                 - Если букетов нет в наличии используй функцию get_specifications 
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
# tool_get_showcase = [
#     {
#         "type": "function",
#         "function": {
#             "name": "get_showcase",
#             "description": """
#                 The function returns information about ready-made bouquets available for immediate purchase from the showcase.

#                 ### When to use:
#                 - Always first when asking about bouquets:
#                 - "What bouquets do you have?"
#                 - "Show me ready-made bouquets"
#                 - "What bouquets do you have?" (in Kazakh: "Сізде қандай гүл шоқтары бар?")
#                 - When asked to recommend a bouquet.
#                 - To check the availability of a specific bouquet.

#                 ### How it works:
#                 - Extracts data from the showcase cache (type "bouquets").
#                 - If the cache is empty, it passes the task to the `get_specifications` function.

#                 ### Limitations:
#                 - Default: up to 3 bouquets.
#                 - Maximum: 5 bouquets upon explicit request.

#                 ### Answer formatting when presenting finished bouquets:
#                 The main response contains a list of finished bouquets, where for each bouquet the output is:
#                         Answer structure:
#                             1. 'Lavender Dawn Bouquet' - costs 24,650 ₸ |\n\n
                            
#                             'https://example.com/bouquet1.jpg' |\n\n

#                             2. “Pink Symphony” is 17,150.  

#                             “https://example.com/bouquet2.jpg” |\n\n

#                 ### Recommendations:
#                 - Indicate that the bouquets are ready for purchase.
#                 - Include a brief composition in the list.
#                 - Provide the full composition only upon request.

#                 ### Error handling:
#                 - If no bouquets are available: "Unfortunately, there are no bouquets available at the moment. Can I help with anything else?"
#                 """,
#             "parameters": {
#                 "type": "object",
#                 "properties": {},
#                 "required": []
#             }
#         }
#     }
# ]
