import os
import requests
import logging
from dotenv import load_dotenv

from src.bot.sendpulse.api.sendpulse_token import SendPulseToken

# Загрузка переменных окружения
load_dotenv('config/.env', override=True)

class SendPulseAPI:
    def __init__(self, refresh_threshold=300):
        self.client_id = os.getenv('client_id')
        self.client_secret = os.getenv('client_secret')
        self.token_manager = SendPulseToken(self.client_id, self.client_secret, refresh_threshold)

    def send_message_user(self, user_id, response_gpt, image_url):
        """
        Отправляет сообщение пользователю через API SendPulse для Instagram.
        """
        token = self.token_manager.get_tokens()
        url = "https://api.sendpulse.com/instagram/contacts/send"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        messages = [
            {
                "type": "text",
                "message": {
                    "text": response_gpt
                }
            }
        ]

        if image_url:
            messages.append({
                "type": "image",
                "message": {
                    "attachment": {
                        "type": "image",
                        "payload": {
                            "is_external_attachment": True,
                            "url": image_url
                        }
                    }
                }
            })

        payload = {
            "contact_id": user_id,
            "messages": messages
        }

        response = requests.post(url, headers=headers, json=payload)
        if response.status_code == 200:
            logging.info(response.json())
        else:
            logging.error(f"Ошибка: {response.status_code}")
            logging.error(response.text)

    def get_list_message_by_id(self, user_id, message_id):
        """
        Получает текст сообщения по заданному message_id для указанного пользователя через API SendPulse.
        """
        token = self.token_manager.get_tokens()
        url = "https://api.sendpulse.com/instagram/chats/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        params = {
            "contact_id": user_id,
            "size": 50,
            "skip": 0,
            "order": "asc"
        }

        response = requests.get(url, headers=headers, params=params)
        if response.status_code == 200:
            data = response.json()
            messages = data.get("data", [])

            for msg in messages:
                msg_data = msg.get("data", {})
                if msg_data.get("message_id") == message_id:
                    return msg_data.get("message", {}).get("text")
            logging.warning("Сообщение с указанным message_id не найдено.")
            return None
        else:
            logging.error(f"Ошибка {response.status_code}: {response.text}")
            return None

# Создаем экземпляр класса
sendpulse = SendPulseAPI()