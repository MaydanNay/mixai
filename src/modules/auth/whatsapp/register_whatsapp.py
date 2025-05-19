import os
import httpx
import logging
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
load_dotenv('src/config/.env', override=True)

async def register_whatsapp_account(waba_phone_number_id: str, pin: str="362436"):
    """Асинхронно регистрирует бизнес‑номер WhatsApp в Cloud API."""
    WHATSAPP_ACCESS_TOKEN = os.getenv('WHATSAPP_ACCESS_TOKEN')
    if not WHATSAPP_ACCESS_TOKEN:
        logging.error("Токен доступа не найден. Проверьте файл .env.")
        return "Ошибка: нет токена доступа"

    url = f"https://graph.facebook.com/v22.0/{waba_phone_number_id}/register"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {"messaging_product": "whatsapp", "pin": pin}

    async with httpx.AsyncClient(timeout=None) as client:
        try:
            resp = await client.post(url, json=payload, headers=headers)
        except Exception as e:
            logging.error(f"Исключение при запросе: {e}")
            return f"Ошибка при регистрации: {e}"

    if resp.status_code == 200:
        logging.info("Номер успешно зарегистрирован.")
        return "Номер успешно зарегистрирован"
    else:
        logging.error(f"Ошибка регистрации: {resp.status_code} {resp.text}")
        return f"Ошибка регистрации: {resp.status_code} {resp.text}"
