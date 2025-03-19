import json
import requests
import logging

from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection

async def create_customer(bot_id, user_name, user_phone, user_instagram, user_gender):
    auth_data = pasiflora_connection(bot_id)
    BASE_URL = auth_data[2]
    headers = auth_data[3]
    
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