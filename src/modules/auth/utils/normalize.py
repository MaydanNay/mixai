import re

def normalize_phone(phone: str) -> str:
    """Убираем все не-цифры и делаем +<digits>.
    Подстраивайте под ваш формат (E.164) при необходимости.
    """
    if not phone:
        return phone
    digits = re.sub(r'\D', '', phone)
    if not digits:
        return phone
    if len(digits) == 10:
        digits = '7' + digits
    return f"+{digits}"