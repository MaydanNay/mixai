from fatsecret import Fatsecret

# Вставь свои ключи API
consumer_key = 'your_consumer_key'
consumer_secret = 'your_consumer_secret'

# Инициализация Fatsecret с ключами
fs = Fatsecret(consumer_key, consumer_secret)

def get_bju_per_100g(food_name):
    """
    Функция для получения БЖУ на 100 г продукта.
    
    :param food_name: Название продукта
    :return: Словарь с белками, жирами и углеводами на 100 г или None, если данные не найдены
    """
    # Поиск продукта по названию
    search_results = fs.foods_search(search_expression=food_name)
    if not search_results:
        return None
    
    # Берём первый результат поиска
    food_id = search_results[0]['food_id']
    
    # Получаем подробную информацию о продукте
    food_details = fs.food_get(food_id=food_id)
    
    # Проверяем, есть ли данные о порциях
    servings = food_details['servings']['serving']
    if isinstance(servings, list):
        for serving in servings:
            if serving.get('metric_serving_unit') == 'g':
                amount = float(serving['metric_serving_amount'])
                protein = float(serving['protein']) * 100 / amount
                fat = float(serving['fat']) * 100 / amount
                carbohydrate = float(serving['carbohydrate']) * 100 / amount
                return {'protein': protein, 'fat': fat, 'carbohydrate': carbohydrate}
    else:
        if servings.get('metric_serving_unit') == 'g':
            amount = float(servings['metric_serving_amount'])
            protein = float(servings['protein']) * 100 / amount
            fat = float(servings['fat']) * 100 / amount
            carbohydrate = float(servings['carbohydrate']) * 100 / amount
            return {'protein': protein, 'fat': fat, 'carbohydrate': carbohydrate}
    
    return None

# Пример использования
products = ['apple', 'banana', 'chicken breast']
for product in products:
    bju = get_bju_per_100g(product)
    if bju:
        print(f"{product}: Белки: {bju['protein']:.2f}г, Жиры: {bju['fat']:.2f}г, Углеводы: {bju['carbohydrate']:.2f}г на 100г")
    else:
        print(f"Данные для {product} не найдены")