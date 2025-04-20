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
    
    BASE_URL = "https://foryouflowersuralsk.posiflora.com/api/v1"
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/vnd.api+json'
    }
    
    return BASE_URL, headers

def create_order_source(source_id, title):
    BASE_URL, headers = connection_data()
    url = f"{BASE_URL}/order-sources"
    
    # Формируем payload согласно спецификации:
    payload = {
        "data": [
            {
                "type": "order-sources",  # Тип ресурса, всегда "order-sources"
                "id": source_id,          # Идентификатор источника заказа; должен быть уникальным и непустым
                "attributes": {
                    "title": title        # Название источника, например, "Instagram" или "Site"
                }
            }
        ]
    }
    
    logging.info("Отправка POST-запроса на URL: %s", url)
    logging.info("Payload: %s", json.dumps(payload, indent=2, ensure_ascii=False))
    
    response = requests.post(url, headers=headers, json=payload)
    
    if response.status_code == 201:
        logging.info("Источник заказа успешно создан.")
        print(json.dumps(response.json(), indent=4, ensure_ascii=False))
    else:
        logging.error("Ошибка: %s", response.status_code)
        print(response.text)

if __name__ == '__main__':
    # Пример вызова функции: создается источник заказа с заданным id и названием "Instagram"
    create_order_source("8ff96cb7-0af1-4bc9-a83e-3ab919d3d3ee", "Instagram")
