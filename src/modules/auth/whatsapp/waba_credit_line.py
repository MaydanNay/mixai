import logging
import requests

# Замените на ваши значения
WHATSAPP_ACCESS_TOKEN = "EAAOID8ZBfnYUBO4NUArZBu7phVm26e26oenZC3cSCaQTmFovVLdGyo8jQxkv5BZAwjm0aAKZCnH0nSZBq14Rcs7qklMNLPRBHKTGEe8Wfor9riziZAewwSE8gqeYWUZC6r0nr6A0ZC6R4N0cbZAnIZBWbKlKPYlk9fnQYZCKQZC2HTNbmGZAx7fICeJBkq871SNhW1vUjXONRDrDQWFUv4VZCZAPf4FHgtPsdIwm1D0jBuSEx70R"
WHATSAPP_SYSTEM_USER_ID = "1132215088289071"

def get_credit_line():
    url = f"https://graph.facebook.com/v22.0/{WHATSAPP_SYSTEM_USER_ID}/extendedcredits"
    headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}

    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        extended_credit_id = response.json()["data"][0]["id"]
        print(f"ID кредитной линии: {extended_credit_id}")
    else:
        print(f"Ошибка: {response.text}")
    return extended_credit_id


def line_of_credit(waba_id, extended_credit_id):
    url = f"https://graph.facebook.com/v22.0/{extended_credit_id}/whatsapp_credit_sharing_and_attach"
    params = {
        "waba_currency": "USD",
        "waba_id": waba_id
    }
    headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}

    response = requests.post(url, params=params, headers=headers)
    if response.status_code == 200:
        allocation_config_id = response.json()["allocation_config_id"]
        logging.info(f"Кредитная линия предоставлена. ID конфигурации: {allocation_config_id}")
    else:
        logging.error(f"Ошибка при предоставлении кредитной линии: {response.text}")
        raise Exception(f"Не удалось предоставить кредитную линию: {response.text}")

# Отзыв доступа к кредитной линии
# Замените на ваши значения
# WABA_ID = "id_аккаунта_whatsapp_business_клиента"

# url = f"https://graph.facebook.com/{API_VERSION}/{WABA_ID}?fields=owner_business_info"
# headers = {"Authorization": f"Bearer {SYSTEM_TOKEN}"}

# response = requests.get(url, headers=headers)

# if response.status_code == 200:
#     business_portfolio_id = response.json()["owner_business_info"]["id"]
#     print(f"ID бизнес-портфолио клиента: {business_portfolio_id}")
# else:
#     print(f"Ошибка: {response.text}")


# Получение ID конфигурации распределения
# url = f"https://graph.facebook.com/{API_VERSION}/{extended_credit_id}/owning_credit_allocation_configs"
# params = {"receiving_business_id": business_portfolio_id}
# headers = {"Authorization": f"Bearer {SYSTEM_TOKEN}"}

# response = requests.get(url, params=params, headers=headers)

# if response.status_code == 200:
#     allocation_config_id = response.json()["data"][0]["id"]
#     print(f"ID конфигурации распределения: {allocation_config_id}")
# else:
#     print(f"Ошибка: {response.text}")

# # Отзыв доступа
# url = f"https://graph.facebook.com/{API_VERSION}/{allocation_config_id}"
# headers = {"Authorization": f"Bearer {SYSTEM_TOKEN}"}

# response = requests.delete(url, headers=headers)

# if response.status_code == 200:
#     print("Доступ к кредитной линии успешно отозван")
# else:
#     print(f"Ошибка: {response.text}")