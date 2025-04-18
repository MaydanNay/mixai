import re
import time
import asyncio
import logging
from typing import Any, Dict
import phonenumbers
from phonenumbers.phonenumberutil import NumberParseException

async def phone_verification(user_phone):
    """
    Цикличная проверка и обработка номера телефона клиента.
    """
    if not user_phone or not str(user_phone).strip():
        return ""
    
    start_time = time.monotonic()

    # Повторяем попытки в течение 20 секунд
    while time.monotonic() - start_time < 20:
        # Извлекаем только цифры из входной строки
        phone_digits = ''.join(re.findall(r'\d+', str(user_phone)))
        logging.info(f"Номер для обработки: {phone_digits}")
        
        # Если номер начинается с "8" и имеет 11 цифр, заменяем его на формат с кодом страны
        if phone_digits.startswith("8") and len(phone_digits) == 11:
            phone_digits = "+7" + phone_digits[1:]
        try:
            parsed = phonenumbers.parse(phone_digits, "KZ")
            if phonenumbers.is_valid_number(parsed):
                national_number = parsed.national_number
                return str(national_number)
        except NumberParseException as e:
            logging.error(f"Ошибка разбора номера: {e}")
        
        await asyncio.sleep(0.5)
    return {"error": "Не удалось определить номер телефона за 20 секунд"}


# async def phone_verification(raw_input: str, timeout: float = 20.0) -> Dict[str, Any]:
#     """
#     Асинхронно парсит телефонный номер в E.164 за заданный таймаут.
#     Возвращает dict с ключами 'success': bool, и либо 'phone', либо 'error'.
#     """
#     if not raw_input or not str(raw_input).strip():
#         return ""
    
#     start = asyncio.get_event_loop().time()
#     while asyncio.get_event_loop().time() - start < timeout:
#         s = str(raw_input).strip()

#         # Оставляем цифры и ведущий '+'
#         cleaned = re.sub(r'[^\d+]', '', s)
#         if not cleaned:
#             return {"success": False, "error": "Номер не содержит цифр или '+'"}
        
#         # Если нет ведущего '+', добавляем код региона Казахстана
#         if not cleaned.startswith('+'):
#             cleaned = '+7' + cleaned.lstrip('8')  # если пользователь вводил 8xxx…, перейдёт в +7xxx…

#         try:
#             phone_obj = phonenumbers.parse(cleaned, None)  # без дефолт‑региона
#             if not phonenumbers.is_possible_number(phone_obj):
#                 return {"success": False, "error": "Невозможный номер телефона"}
#             if not phonenumbers.is_valid_number(phone_obj):
#                 return {"success": False, "error": "Невалидный номер телефона"}
            
#             # Всё ок, возвращаем в стандарте E.164
#             e164 = phonenumbers.format_number(
#                 phone_obj,
#                 phonenumbers.PhoneNumberFormat.E164
#             )
#             return {e164}
#         except NumberParseException as e:
#             logging.warning(f"Ошибка парсинга '{cleaned}': {e}")
#             return {"success": False, "error": str(e)}

#     return {"success": False, "error": f"Не удалось определить номер за {timeout} секунд"}
