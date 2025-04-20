import os
from dotenv import load_dotenv
import httpx
import json
import logging

logging.basicConfig(level=logging.INFO)

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

def register_whatsapp_account(
    cc: str,
    phone_number: str,
    method: str,
    cert: str,
    pin: str = None
):
    """
    Регистрирует аккаунт WhatsApp Business через конечную точку /v1/account.
    
    Параметры:
      cc: Цифровой код страны (например, "7" для России).
      phone_number: Номер телефона без кода страны и знака "+".
      method: Способ получения кода регистрации ("sms" или "voice").
      cert: Сертификат в кодировке Base64 (полученный из WhatsApp Manager).
      pin: Опционально, существующий шестизначный PIN (если используется двухшаговая проверка).
    
    При успешном выполнении:
      - Статус 201 (Created): аккаунт уже существует.
      - Статус 202 (Accepted): регистрация начата, ожидайте код подтверждения (SMS или голосовой вызов).
    """
    # Замените на валидный OAuth 2.0 Access Token
    ACCESS_TOKEN = os.getenv('WHATSAPP_ACCESS_TOKEN')
    # Добавляем access_token как параметр в URL
    url = f"https://graph.whatsapp.com/v1/account?access_token={ACCESS_TOKEN}"
    payload = {
        "cc": cc,
        "phone_number": phone_number,
        "method": method,
        "cert": cert
    }
    if pin:
        payload["pin"] = pin

    try:
        response = httpx.post(url, json=payload)
        if response.status_code == 201:
            logging.info("Аккаунт уже существует. Регистрация не требуется.")
        elif response.status_code == 202:
            data = response.json()
            
            # В ответе содержится отображаемое имя (vname), извлечённое из сертификата.
            vname = data.get("account", [{}])[0].get("vname", "")
            logging.info(f"Аккаунт зарегистрирован. Отображаемое имя: {vname}")
        else:
            logging.error(f"Ошибка регистрации: {response.status_code} {response.text}")
        return response
    except Exception as e:
        logging.error(f"Исключение при регистрации аккаунта: {e}")
        return None

if __name__ == "__main__":
    COUNTRY_CODE = "7"                         # Код страны (например, "7" для России)
    PHONE_NUMBER = "7073568753"                # Номер телефона без кода страны
    METHOD = "sms"                             # Способ получения кода ("sms" или "voice")
    CERT_BASE64 = "CmIKHgiE+Jv1gJa2AxIGZW50OndhIgVNaXhBSVCYw+e/BhpAqcfx7jWZKynwujTVK15e6OpKMxyE8tST3hc+viBpkXcde+Y4NkjQy4cVQReZsvPsQwnHTdStS682yFoJ2ZPhDRItbWJhj7zkuF3gQ4m1mKtuLJNS4+Bf7VjeoXOHaI1tQ5X7IBNEPv/2qTUjBuSa"
    PIN_CODE = None                            # Если двухшаговая проверка включена, укажите PIN

    register_whatsapp_account(COUNTRY_CODE, PHONE_NUMBER, METHOD, CERT_BASE64, PIN_CODE)
