import os
import httpx
import logging
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

async def register_whatsapp_account(waba_phone_number_id: str, pin: str="362436"):
    """Регистрирует бизнес-номер WhatsApp в Cloud API.

    :param phone_number_id: Идентификатор номера телефона в формате строки.
    :param pin: 6-значный PIN-код для двухфакторной аутентификации.
    """
    WHATSAPP_ACCESS_TOKEN = os.getenv('WHATSAPP_ACCESS_TOKEN')
    if not WHATSAPP_ACCESS_TOKEN:
        logging.error("Токен доступа не найден. Проверьте файл .env.")
        return

    url = f"https://graph.facebook.com/v22.0/{waba_phone_number_id}/register"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "pin": pin
    }
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=None)
        if response.status_code == 200:
            logging.info("Номер успешно зарегистрирован.")
            return f"Номер успешно зарегистрирован"
        else:
            logging.error(f"Ошибка регистрации: {response.status_code} {response.text}")
            return f"Ошибка регистрации: {response.status_code} {response.text}"
    except Exception as e:
        logging.error(f"Исключение при регистрации номера: {e}")
        return f"Ошибка при регистрации {e}"