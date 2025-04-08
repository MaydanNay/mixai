import logging
import os
import requests
import json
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

def list_workers():
    access_token, refresh_token, BASE_URL, headers = connection_data()
    # url = f'{BASE_URL}/workers'

    filter_params = 'page[size]=300'
    url = f'{BASE_URL}/specifications?{filter_params}'
    
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            logging.info("Список работников успешно получен:")
            logging.info(json.dumps(response.json(), indent=4, ensure_ascii=False))
        else:
            logging.error(f"Ошибка: {response.status_code}")
            logging.info(response.text)
    except Exception as e:
        print("Ошибка при выполнении запроса:", e)

list_workers()
