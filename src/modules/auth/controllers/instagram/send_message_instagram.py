import json
import logging
import requests

# URL и токен авторизации
url = "https://graph.instagram.com/v21.0/me/messages"
token = "IGAAKi8AS9NYFBZAE16a010STZAvSmFYbFNyUUhDdVZAWOWFWS2U5Q0NERkJ3UlJ2UnJPZAW9XT0gtMWhGZADlJWGtLZAGRqN1VYX3VxekQ4UzVKclIxS2dNY3Q4N1lTMXZAUSjFVU2xIQmFydjlyaVRWYnVKb3pSQTFEWGtUdEpsZAmdpbwZDZD"

# Текст сообщения
message_text = "Хай бро"

# ID получателя
recipient_id = 1265939834295003

# Заголовки запроса
headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}

# Формирование данных запроса
data = {
    "message": json.dumps({"text": message_text}),
    "recipient": json.dumps({"id": recipient_id})
}

# Отправка POST-запроса
response = requests.post(url, headers=headers, json=data)

# Вывод результата запроса
logging.info("Статус код:", response.status_code)
logging.info("Ответ сервера:", response.text)
