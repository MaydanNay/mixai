import json
import requests
import logging
import os
from dotenv import load_dotenv

# Функция загрузки данных соединения
def connection_data():
    try:
        # Загружаем переменные окружения
        load_dotenv('src/config/.env', override=True)
        
        # Настройка логирования
        logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

        # API URL и токен
        access_token = os.getenv('accessToken') 
        if not access_token:
            logging.error("accessToken отсутствует. Убедитесь, что токен задан в .env.")
            exit(1)

        refresh_token = os.getenv('refreshToken')
        if not refresh_token:
            logging.error("refreshToken отсутствует. Убедитесь, что токен задан в .env.")
            exit(1)
        
        BASE_URL = "https://foryouflowersuralsk.posiflora.com/api/v1"

        # Функция получения заголовков с актуальным токеном
        def get_headers():
            load_dotenv('config/.env', override=True)  # Загружаем свежие токены
            access_token = os.getenv('accessToken')

            return {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/vnd.api+json'
            }
        # Заголовки запроса с авторизацией
        headers = get_headers()
    finally:
        logging.info('Готово')

    return access_token, refresh_token, BASE_URL, headers

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

def update_customer(client_id, user_name, user_birthday, user_email, user_instagram, user_gender, user_phone, notes):
    access_token, refresh_token, BASE_URL, headers = connection_data()
    url = f"{BASE_URL}/customers/{client_id}"
    
    payload = {
        "data": {
            "type": "customers",
            "id": client_id,
            "attributes": {
                "title": user_name,
                "birthday": user_birthday,
                "email": user_email,
                "instagram": user_instagram,
                "notes": notes,
                "gender": user_gender,
                "phone": user_phone,
            }
        }
    }
    
    # Используем параметр json для передачи payload
    response = requests.patch(url, headers=headers, json=payload)
    
    if response.status_code == 200:
        logging.info("Клиент обновлен успешно: %s", response.json())
    else:
        logging.error("Ошибка обновления клиента: %s %s", response.status_code, response.text)

client_id, user_name, user_birthday, user_email, user_instagram, user_gender, user_phone = None
notes = "Клиент обновлен AI-сотрудником"

update_customer(client_id, user_name, user_birthday, user_email, user_instagram, user_gender, user_phone, notes)
