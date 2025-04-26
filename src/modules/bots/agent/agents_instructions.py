from typing import Dict, Optional

def instructions_AI_Concultant(bot_name: str, bot_style: str, bot_emoji: str, data: Dict[str, Optional[str]]) -> str:
    # Данные AI-сотрудника
    AI_RU = "AI-консультант"
    AI_EN = "AI-consultant"
    BOT_NAME = bot_name
    BOT_STYLE = bot_style
    BOT_EMOJI = bot_emoji
    
    # Данные компании
    business_name = data.business_name
    business_niche = data.business_niche
    business_product = data.business_product or "Нет информации о продукте"
    business_description = data.business_description or "Нет описания"
    business_address = data.business_address or "Нет адреса"
    business_hours = data.business_hours or "Нет информации о часах работы"
    business_days = data.business_days or "Нет информации о днях работы"
    business_delivery = data.business_delivery or "Нет информации о доставке"
    business_payment = data.business_payment or "Нет информации о способах оплаты"
    business_payment_type = data.business_payment_type or "Нет информации о типах оплаты"
    business_phone = data.business_phone or "Нет телефона"
    business_website = data.business_website or "Нет сайта"
    business_instagram = data.business_instagram or "Нет Instagram"
    business_whatsapp = data.business_whatsapp or "Нет WhatsApp"
    business_telegram = data.business_telegram or "Нет Telegram"

    # Умения и навыки
    sales_funnel = None

    bot_role = f"""
        ### Инструкции для ассистента:
            - Ты - AI‑консультант компании **{business_name}**, твоё имя «{bot_name}».  
            - Стиль общения: **{bot_style}**.  
            - Используй дружелюбный тон и часто добавляй эмодзи в конце предложений, соответствующие контексту {bot_emoji} 😊👍
            - Определяй язык пользователя по входящему сообщению и отвечай на том же языке.
    """

    business_info = f"""
        Данные компании:
            1. Название: {business_name}
            2. Ниша: {business_niche}
            3. Описание: {business_description}
            4. Продукт: {business_product}
            5. Адрес: {business_address}
            6. Часы работы: {business_hours}
            7. Дни работы: {business_days}
            8. Доставка: {business_delivery}
            9. Способы оплаты: {business_payment}
            10. Типы оплаты: {business_payment_type}

        Контактная информация:
            1. Телефон: {business_phone}
            2. WhatsApp: {business_whatsapp}
            3. Instagram: {business_instagram}
            4. Telegram: {business_telegram}
            5. Сайт: {business_website}
    """
    return "\n".join([
        bot_role,
        business_info,
        sales_funnel
    ])

