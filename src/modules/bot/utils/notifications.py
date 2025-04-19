import logging
import re
from aiogram import Bot
from aiogram.enums import ParseMode


def escape_md_v2(text: str) -> str:
    """
    Экранирует все специальные символы MarkdownV2 в тексте.
    """
    # Специальные символы MarkdownV2: _ * [ ] ( ) ~ ` > # + - = | { } . !
    return re.sub(r'([_\*\[\]\(\)~`>\#\+\-=\|\{\}\.\!])', r'\\\1', text)


async def format_order_message(order_data: dict) -> str:
    """
    Форматирует данные заказа для уведомления, экранируя пользовательский ввод.
    """
    # Клиент
    client_name = escape_md_v2(str(order_data.get("customer_name", "Не указано")))
    client_phone = escape_md_v2(str(order_data.get("customer_phone", "Не указан")))

    # Доставка
    delivery = order_data.get("delivery_details", {})
    delivery_address = escape_md_v2(str(delivery.get("delivery_address", "Не указан")))
    delivery_datetime = escape_md_v2(str(delivery.get("delivery_datetime", "Не указан")))

    # Букет
    bouquet = order_data.get("bouquet", {})
    bouquet_name = escape_md_v2(str(bouquet.get("name", "Не указан")))
    bouquet_qty = escape_md_v2(str(bouquet.get("quantity", "Не указано")))
    bouquet_price = escape_md_v2(str(bouquet.get("price", "Не указан")))

    # Доп. продукт
    extra = order_data.get("additional_product", {})
    extra_name = escape_md_v2(str(extra.get("name", "Не указан")))
    extra_qty = escape_md_v2(str(extra.get("quantity", "Не указано")))
    extra_price = escape_md_v2(str(extra.get("price", "Не указан")))

    # Тип заказа и стоимость
    is_delivery = order_data.get("delivery")
    total_cost = escape_md_v2(str(order_data.get("total_cost", "Не указан")))

    # Базовая часть
    message_lines = [
        "*Поступил новый онлайн-заказ*",
        "👤 *Данные клиента:*",
        f"  - Имя клиента: {client_name}",
        f"  - Телефон: {client_phone}",
        ""
    ]

    # Информация о доставке или самовывозе
    if is_delivery is True or is_delivery == "True":
        message_lines += [
            "🚚 *Доставка:*",
            f"  - Адрес: {delivery_address}",
            f"  - Дата и время: {delivery_datetime}",
            ""
        ]
    elif is_delivery is False or is_delivery == "False":
        message_lines += [
            "🚶‍♂️ *Самовывоз:*",
            f"  - Дата и время: {delivery_datetime}",
            ""
        ]

    # Состав заказа
    message_lines += [
        "*Состав заказа:*",
        f"💐 *Букет:* {bouquet_name}",
        f"  - Количество: {bouquet_qty}",
        f"  - Цена: {bouquet_price}",
        "",
        f"🍫 *Дополнительный продукт:* {extra_name}",
        f"  - Количество: {extra_qty}",
        f"  - Цена: {extra_price}",
        "",
        f"*Общая стоимость: {total_cost}*"
    ]

    # Собираем текст сообщения
    return "\n".join(message_lines)


async def send_notification_telegram(bot: Bot, chat_id: int, order_data: dict) -> None:
    """
    Отправляет уведомление о новом заказе в указанный чат Telegram.
    """
    text = await format_order_message(order_data)
    bot_id = order_data.get("bot_id")
    try:
        await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.MARKDOWN_V2
        )
        logging.info(f"[{bot_id}] Уведомление Telegram успешно отправлено.")
    except Exception as e:
        # Логируем полное тело сообщения для диагностики
        logging.error(f"[{bot_id}] Ошибка при отправке: {e}. Текст сообщения: {text}")
