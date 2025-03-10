import requests
import json
import requests
import logging
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora

def create_customer(user_name, user_phone, user_instagram, user_gender):
    access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
    url = f'{BASE_URL}/customers'

    # Создание JSON-пейлоада с использованием переменных
    payload = {
        "data": {
            "type": "customers",
            "attributes": {
                "countryCode": 7,
                "gender": user_gender,
                "instagram": user_instagram,
                "isPerson": True,
                "notes": "Этот клиент создан AI-менеджером",
                "phone": user_phone,
                "status": "on",
                "title": user_name
            },
            "relationships": {
                "bonusGroup": {
                    "data": None
                },
                "discountGroups": {
                    "data": []
                }
            }
        }
    }

    # Отправка POST-запроса
    response = requests.post(url, headers=headers, data=json.dumps(payload))
    if response.status_code == 201:
        logging.info("Клиент создан успешно:", response.json())
    else:
        logging.error(f"Ошибка: {response.status_code}, {response.text}")