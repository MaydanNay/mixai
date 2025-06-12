import textwrap

async def agent_config(
    business_name, 
    business_niche, 
    business_description, 
    business_address, 
    business_payment, 
    business_delivery, 
    business_schedule, 
    business_phones,
    business_links
):
    schedule_repr = ", ".join(
        f"{i['day_start']}-{i['day_end']} {i['time_start']}-{i['time_end']}"
        for i in business_schedule
    )

    INSTRUCTION = textwrap.dedent(f"""
        Данные компании:
        1. Название: {business_name}
        2. Описание: {business_description or "—"}
        3. Ниша: {business_niche}
        4. Адрес: {business_address}
        5. Оплата: {business_payment}
        6. Доставка: {business_delivery}
        7. График работы: {schedule_repr or "—"}
        8. Контакты: {business_phones}
        9. Ссылки: {business_links}
    """).strip()

    return INSTRUCTION