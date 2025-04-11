import os
from urllib import response
import requests
import logging
# from .SendPulseToken import SendPulseToken

SendPulseToken = None

class SendPulseAPI:
    def __init__(self, refresh_threshold=300):
        self.client_id = os.getenv('client_id')
        self.client_secret = os.getenv('client_secret')
        self.token_manager = SendPulseToken(self.client_id, self.client_secret, refresh_threshold)

    def send_message_user(self, user_id, response_gpt, image_url):
            logging.error(response.text)

    def get_list_message_by_id(self, user_id, message_id):
        token = self.token_manager.get_token()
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

sendpulse = SendPulseAPI()