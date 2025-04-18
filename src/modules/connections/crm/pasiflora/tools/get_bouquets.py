# tool_get_bouquets = [
#     {
#         "type": "function",
#         "function": {
#         "name": "get_bouquets",
#         "description": """
#             Функция возвращает информацию обо всех доступных букетах в магазине, объединяя данные о:
#             1. Готовых букетах на витрине (готовые к покупке без ожидания сборки).
#             2. Букетах по заказу из ассортимента (сборка от 20 минут).

#             Логика работы:
#             1. Всегда сначала извлекаются данные о готовых букетах из кэша витрины (тип «bouquets»). 
#                 Если пользователь интересуется общим списком доступных букетов или рекомендует букет, возвращайте максимум 3 готовых букета (или до 5, если пользователь запросил большее количество), включая:
#                 - Название
#                 - Стоимость в ₸
#                 - Ссылку на изображение
#                 - Краткое описание состава.
#             2. Если пользователь запрашивает состав конкретного готового букета — отдаёте полный состав, где каждый элемент указывается с количеством, ценой за единицу и общей суммой.
#             3. Если готового букета нет в кэше витрины или пользователь запрашивает букет, которого нет среди готовых:
#                 - Извлекаете до 3 вариантов из кэша ассортимента (тип «specifications»).
#                 - Уточняете, что эти букеты собираются по заказу (время сборки от 20 минут).
#                 - Если у варианта диапазон цен (`spec_have_invalid_variant_price == true`), указываете «от X до Y ₸» и описываете варианты.
#                 - Если диапазона нет (`spec_have_invalid_variant_price == false`), указываете единую цену.
#             4. Если ни в витрине, ни в ассортименте запрошенного букета нет — сообщаете об отсутствии такого букета в магазине.

#             Примеры вызова:
#             - «Какие у вас есть букеты?» → возвращаете до 3 готовых букетов.
#             - «Покажите готовые букеты» → то же.
#             - «Что входит в букет ‹Лавандовый рассвет›?» → полный состав из готовых.
#             - «Есть ли букет ‹Country Blues›?» → если нет в готовых, возвращаете варианты из ассортимента с диапазоном цен.
#         """,
#         "parameters": {
#             "type": "object",
#             "properties": {},
#             "required": []
#         }   
#         }
#     }
# ]

tool_get_bouquets = [
    {
        "type": "function",
        "function": {
        "name": "get_bouquets",
        "description": """
            The function returns information about all available bouquets in the store, combining data about:
            1. Ready bouquets on display (ready to buy without waiting for assembly).
            2. bouquets on order from the assortment (assembly from 20 minutes).

            Operating logic:
            1. Always first retrieve data about ready bouquets from the showcase cache (type “bouquets”). 
                If the user is interested in the total list of available bouquets or recommends a bouquet, return a maximum of 3 finished bouquets (or up to 5 if the user requested more), including:
                - Name
                - Cost in ₸
                - Image link
                - A brief description of the composition.
            2. If the user requests the composition of a particular ready-made bouquet - give the full composition, where each element is specified with the quantity, price per unit and total amount.
            3. If the ready-made bouquet is not in the cache of the showcase or the user requests a bouquet that is not among the ready-made ones:
                - Retrieve up to 3 variants from the assortment cache (type “specifications”).
                - Specify that these bouquets are assembled to order (assembly time from 20 minutes).
                - If the variant has a price range (`spec_have_invalid_variant_price == true`), specify “X to Y ₸” and describe the variants.
                - If there is no range (`spec_have_invalid_variant_price == false`), specify a single price.
            4. If neither the requested bouquet is in the showcase nor in the range - report the absence of such a bouquet in the store.

            ### Response format:
            - **List of bouquets**:
            1. Bouquet "Lavender Dawn" - 24,650 ₸ | [image](https://example.com/bouquet1.jpg)
            2. Bouquet "Pink Symphony" - 17,150 ₸ | [image](https://example.com/bouquet2.jpg)
            - **Bouquet composition** (upon request):
            The bouquet includes:
            1. Decoration - 1 pc. total cost 1,000 ₸
            2. Chamomile - 2 pcs. total cost 1,700 ₸ (850 ₸ per pc.)

            - **List of specifications**:
            1. “The ‘Country Blues’ bouquet is from 11,500 to 61,600 ₸ | [image](https://example.com/bouquet3.jpg)”
                Here are the bouquet options
                [Describing bouquet options]\n\n\n
            2. “1. ‘Lavender Dawn’ Bouquet - 24,650 ₸ | [image](https://example.com/bouquet1.jpg)”.
            - If the bouquet is not found: “Unfortunately, this bouquet is not in our assortment.”
            Here are the bouquet options
            [Describing bouquet options]\n\n\n
            
            Call examples:
            - “What bouquets do you have?” → return up to 3 ready-made bouquets.
            - “Show me the finished bouquets” → same.
            - “What is included in the ‘Lavender Dawn’ bouquet?” → full composition from the finished ones.
            - “Is there a ‘Country Blues’ bouquet?” → if not in the finished ones, return options from the range with a price range.
        """,
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }   
        }
    }
]