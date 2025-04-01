import json
import logging
import requests

# URL и токен авторизации
url = "https://graph.instagram.com/v21.0/me/messages"
token = "IGAAKi8AS9NYFBZAE84UV9lQnJIQ0d3LXZAsV2F2VlhUU2NQRl9QcnktS3hoZAk1rRk9GbTZALUVd0SnB0X3M5dXpKaVdPWHJCSjNLdlRDenE4YjJZAYlNVSmdIVXNkY1FlSGE0cXNfUjZAPYmtXV3cwQ09Sd2JR"

# Текст сообщения
assistant_text = ""
assistant_image = ""

# ID получателя
user_id = ""

def send_message_user(user_id, assistant_text, assistant_image):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    messages = {
        "recipient": {
            "id": user_id
            },
        "message": {
            "text": assistant_text
            }
    }
    
    if assistant_image:
        messages = {
            "recipient": {
                "id": user_id
            },
            "message" :{
                "attachment":{
                    "type":"image",
                    "payload":{
                        "url": assistant_image,
                    }
                }
            }
        }

    # Отправка POST-запроса
    response = requests.post(url, headers=headers, json=messages)

    # Вывод результата запроса
    logging.info(f"Статус код: {response.status_code}")
    logging.info(f"Ответ сервера: {response.text}")