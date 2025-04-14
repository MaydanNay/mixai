# json-функций
tool_check_get_showcase = [
    {
        "type": "function",
        "function": {
            "name": "check_get_showcase",
            "description": """
                Функция выполняет поиск букета на витрине по нечеткому (приблизительному) названию, указанному пользователем.
                Если пользователь вводит неточное название (например, 'Пион' вместо 'Пионы рассвет'), функция должна проанализировать доступные варианты, выбрать наиболее релевантный букет, вернуть его bouquet_id и bouquet_name для дальнейшего оформления заказа, включая запуск функции order_data_collection.
            """,
            "parameters": {
                "type": "object",
                "properties": {                    
                    "bouquet_name": {
                        "type": "string",
                        "description": "название букета букета"
                    }
                },
                "required": ["bouquet_name"]
            }
        }
    }
]