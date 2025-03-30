import requests

# URL для получения токена
url = "https://graph.instagram.com/access_token"

# Параметры запроса
params = {
    "grant_type": "ig_exchange_token",
    "client_secret": "77b7c70cd7cb8bf786de6c8736659952",
    "access_token": "IGAAKi8AS9NYFBZAE1QZAXBOTVVBVzg1SDZAxaEM1NC14MXhVTGEtTkw3NlRucGxIbTBENnNIUWhfVlZAkYjVTU3VFRUNpejNrZA0dzYUM0SGV1Tmp1d09GOGE1VVlBcnY2YVROZAklWbG5WejQ5LUxjZA3lmMDNxcEc0WkxMWS1sTFdDTTNaZAzktOHRXdkpR"
}

# Вариант 1: GET-запрос (как в curl‑команде)
response = requests.get(url, params=params)
print("GET-запрос:")
print("Статус:", response.status_code)
print("Ответ:", response.text)

# Если при выполнении GET-запроса вы получаете ошибку,
# попробуйте использовать POST-запрос:
response_post = requests.post(url, data=params)
print("\nPOST-запрос:")
print("Статус:", response_post.status_code)
print("Ответ:", response_post.text)
