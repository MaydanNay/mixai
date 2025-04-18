import logging

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.utils.text_decorations import markdown_decoration as md

async def format_order_message(order_data: dict):
    """
    Форматирует данные заказа для уведомления в чат.
    """
    client_name = md.escape_md(order_data.get("customer_name", "Не указано"))
    client_phone = md.escape_md(order_data.get("customer_phone", "Не указан"))

    delivery_basic = order_data.get("delivery_details", {})
    delivery_address = md.escape_md(delivery_basic.get("delivery_address", "Не указан"))
    delivery_datetime = md.escape_md(delivery_basic.get("delivery_datetime", "Не указан"))

    bouquet = order_data.get("bouquet", {})
    bouquet_title = md.escape_md(bouquet.get("name", "Не указан"))
    bouquet_quantity = md.escape_md(str(bouquet.get("quantity", "Не указано")))
    bouquet_price = md.escape_md(str(bouquet.get("price", "Не указан")))

    additional_product = order_data.get("additional_product", {})
    additional_product_name = md.escape_md(additional_product.get("name", "Не указан"))
    additional_product_quantity = md.escape_md(str(additional_product.get("quantity", "Не указано")))
    additional_product_price = md.escape_md(str(additional_product.get("price", "Не указан")))

    order_type = md.escape_md(order_data.get("delivery", "Не указан"))
    total_cost = md.escape_md(str(order_data.get("total_cost", "Не указан")))
    base = (
        f"*Поступил новый онлайн-заказ*\n"
        "👤 *Данные клиента:*\n"
        f"  - Имя клиента: {client_name}\n"
        f"  - Телефон: {client_phone}\n\n"
    )
    if order_type == "Доставка":
        delivery_info = (
            "🚚 *Доставка:*\n"
            f"  - Адрес: {delivery_address}\n"
            f"  - Дата и время: {delivery_datetime}\n\n"
        )
    elif order_type == "Самовывоз":
        delivery_info = (
            "🚶‍♂️ *Самовывоз:*\n"
            f"  - Дата и время: {delivery_datetime}\n\n"
        )
    else:
        delivery_info = ""
    order_details = (
        "*Состав заказа:*\n"
        f"💐 *Букет:* {bouquet_title}\n"
        f"  - Количество: {bouquet_quantity}\n"
        f"  - Цена: {bouquet_price}\n\n"
        f"🍫 *Дополнительный продукт:* {additional_product_name}\n"
        f"  - Количество: {additional_product_quantity}\n"
        f"  - Цена: {additional_product_price}\n\n"
        f"*Общая стоимость: {total_cost}*"
    )
    message_text = base + delivery_info + order_details
    return message_text

async def send_notification_telegram(bot: Bot, chat_id: int, order_data: dict,) -> None:
    """
    Отправляет уведомление о новом заказе в указанный чат.
    """
    message_text = await format_order_message(order_data)
    bot_id = order_data.get("bot_id")
    try:
        await bot.send_message(chat_id=chat_id, text=message_text, parse_mode=ParseMode.MARKDOWN_V2)
        logging.info(f"[{bot_id}] Уведомление telegram для чата успешно отправлено.")
    except Exception as e:
        logging.error(f"[{bot_id}] Ошибка при отправке уведомления для чата: {e}")
