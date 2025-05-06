import json
import requests
import logging

from src.modules.connections.pasiflora.APIs.pasiflora_connection import pasiflora_connection

async def create_customer(agent_id, user_name, user_phone, user_instagram, user_gender):
    auth_data = pasiflora_connection(agent_id)
    BASE_URL = auth_data[2]
    headers = auth_data[3]
    
    url = f'{BASE_URL}/customers'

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
    response = requests.post(url, headers=headers, data=json.dumps(payload))
    if response.status_code == 201:
        logging.info("Клиент создан успешно:", response.json())
    else:
        logging.error(f"Ошибка: {response.status_code}, {response.text}")
        {"error": f"Ошибка: {response.status_code}, {response.text}"}