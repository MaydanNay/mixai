import os
import time
import requests
import logging

class SendPulseToken:
    
    # Инициализация переменных
    def __init__(self, client_id, client_secret, refresh_threshold=300):

        self.client_id = os.getenv('client_id')
        self.client_secret = os.getenv('client_secret')
        self.refresh_threshold = refresh_threshold
        self.token = None
        self.expiration_time = 0  # Unix timestamp, когда токен истечёт

    # Обновляем токен API SendPulse
    def _update_token(self):

        url = "https://api.sendpulse.com/oauth/access_token"
        payload = {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret
        }
        headers = {"Content-Type": "application/json"}

        try:
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            self.token = data.get("access_token")

            # Сохраняем реальное время истечения токена (например, через 3600 сек)
            expires_in = data.get("expires_in", 3600)
            self.expiration_time = time.time() + expires_in
            return self.token
        
        except requests.exceptions.RequestException as e:
            logging.error("Ошибка запроса:", e)
            return None

    # Получаем токен API SendPulse
    def get_token(self):

        # Обновляем токен, если до истечения осталось меньше refresh_threshold секунд
        remaining = self.expiration_time - time.time()
        if self.token is None or remaining < self.refresh_threshold:
            return self._update_token()
        return self.token