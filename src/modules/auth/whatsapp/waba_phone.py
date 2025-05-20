import os
import json
import logging

from src.database.db_connection import db_conn
from src.modules.auth.utils.retry import make_api_call

# Переменные окружения
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")

# Получить номера телефонов
async def waba_phone(waba_id):
    user_phone_number = await make_api_call(
        url=f"https://graph.facebook.com/v22.0/{waba_id}/phone_numbers",
        params={
            "fields": "id,cc,country_dial_code,display_phone_number,verified_name,status,quality_rating,search_visibility,platform_type,code_verification_status",
            "access_token": WHATSAPP_ACCESS_TOKEN})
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

