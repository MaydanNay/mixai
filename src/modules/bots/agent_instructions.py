async def agent_config(
    product,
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

    INSTRUCTION = f"""
        Данные компании:
            1. Название: {business_name}
            2. Описание: {business_description}
            4. Ниша: {business_niche}
            6. Адрес: {business_address}
            7. Оплата {business_payment}
            8. Доставка {business_delivery}
            9. График работы: {schedule_repr}
            10. Контакты {business_phones}
            11. Ссылки {business_links}

        Товары / услуга бизнеса:
            {product}
    """
    return INSTRUCTION