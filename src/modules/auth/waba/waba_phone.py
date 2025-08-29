import os
import json
import httpx
import logging

from src.modules.auth.utils.retry import make_api_call

WHATSAPP_ACCESS_TOKEN = os.getenv('WHATSAPP_ACCESS_TOKEN')

async def waba_phone(waba_id):
    """Получить номера телефонов"""
    user_phone_number = await make_api_call(
        url=f"https://graph.facebook.com/v22.0/{waba_id}/phone_numbers",
        params={
            "fields": "id,cc,country_dial_code,display_phone_number,verified_name,status,quality_rating,search_visibility,platform_type,code_verification_status",
            "access_token": WHATSAPP_ACCESS_TOKEN
        }
    )
    logging.info(f"\nПолучены номера телефонов: {json.dumps(user_phone_number, indent=4, ensure_ascii=False)}\n")

    result_user_phone_number = user_phone_number.get("data", [])
    if result_user_phone_number:
        first_entry = result_user_phone_number[0]
        user_phone_id = first_entry.get("id")
        user_phone_verified_name = first_entry.get("verified_name")
        user_phone_status = first_entry.get("status")
        user_phone = first_entry.get("display_phone_number")
        user_phone_code_verification_status = first_entry.get("code_verification_status")
    else:
        user_phone = None
    return user_phone


async def waba_phone_register(waba_phone_number_id: str, pin: str="362436"):
    """Асинхронно регистрирует бизнес‑номер WhatsApp в Cloud API"""
    url = f"https://graph.facebook.com/v22.0/{waba_phone_number_id}/register"
    payload = {"messaging_product": "whatsapp", "pin": "362436"}
    headers = {
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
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

