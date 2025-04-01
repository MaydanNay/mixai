import json
import logging
import requests

# URL и токен авторизации
url = "https://graph.instagram.com/v21.0/me/messages"
token = "IGAAKi8AS9NYFBZAE84UV9lQnJIQ0d3LXZAsV2F2VlhUU2NQRl9QcnktS3hoZAk1rRk9GbTZALUVd0SnB0X3M5dXpKaVdPWHJCSjNLdlRDenE4YjJZAYlNVSmdIVXNkY1FlSGE0cXNfUjZAPYmtXV3cwQ09Sd2JR"

# Текст сообщения
assistant_text = "Хай бро"
assistant_image = ""

# ID получателя
user_id = 411647108449751

def send_message_user(user_id, assistant_text, assistant_image):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    data = {
        "message": json.dumps({"text": assistant_text}),
        "recipient": json.dumps({"id": user_id})
    }

    # Отправка POST-запроса
    response = requests.post(url, headers=headers, json=data)

    # Вывод результата запроса
    logging.info("Статус код:", response.status_code)
    logging.info("Ответ сервера:", response.text)

send_message_user(user_id, assistant_text, assistant_image)