import logging
import os
import requests
import json
from dotenv import load_dotenv

def connection_data():
    load_dotenv('src/config/.env', override=True)    
    
    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
    
    access_token = os.getenv('accessToken')
    if not access_token:
        logging.error("accessToken отсутствует. Убедитесь, что токен задан в .env.")
        exit(1)
    
    # Базовый URL API (с версии v1)
    BASE_URL = "https://foryouflowersuralsk.posiflora.com/api/v1"
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/vnd.api+json'
    }
    
    return BASE_URL, headers

def get_order_sources():
    BASE_URL, headers = connection_data()
    # Формируем URL для запроса списка источников заказов
    url = f"{BASE_URL}/order-sources"
    logging.info("Отправка запроса GET: %s", url)
    
    response = requests.get(url, headers=headers)
    
    if response.status_code == 200:
        logging.info("Запрос выполнен успешно.")
        return response.json()
    else:
        logging.error("Ошибка запроса (%s): %s", response.status_code, response.text)
        return None

if __name__ == '__main__':
    data = get_order_sources()
    if data:
        print(json.dumps(data, indent=4, ensure_ascii=False))
