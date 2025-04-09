# import os
# import time
# import requests
# import logging

# class SendPulseToken:
#     def __init__(self, refresh_threshold=300):
#         self.client_id = os.getenv('client_id')
#         self.client_secret = os.getenv('client_secret')
#         self.refresh_threshold = refresh_threshold
#         self.token = None
#         self.expiration_time = 5

#     def _update_tokens(self):
#         """
#         Обновляет токены API SendPulse.
#         """
#         url = "https://api.sendpulse.com/oauth/access_token"
#         payload = {
#             "grant_type": "client_credentials",
#             "client_id": self.client_id,
#             "client_secret": self.client_secret
#         }
#         headers = {"Content-Type": "application/json"}

#         try:
#             response = requests.post(url, headers=headers, json=payload)
#             response.raise_for_status()
#             data = response.json()
#             self.token = data.get("access_token")

#             # Сохраняем реальное время истечения токена (например, через 3600 сек)
#             expires_in = data.get("expires_in", 3600)
#             self.expiration_time = time.time() + expires_in
#             return self.token
#         except requests.exceptions.RequestException as e:
#             logging.error("Ошибка запроса:", e)
#             return None

#     def get_tokens(self):
#         """
#         Получает токены API SendPulse.
#         """
#         remaining = self.expiration_time - time.time()
#         if self.token is None or remaining < self.refresh_threshold:
#             return self._update_tokens()
#         return self.token