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
    INSTRUCTION = f"""
        Данные компании:
            1. Название: {business_name}
            2. Описание: {business_description}
            4. Ниша: {business_niche}
            6. Адрес: {business_address}
            7. Оплата {business_payment}
            8. Доставка {business_delivery}
            9. График работы: {', '.join(business_schedule)}
            10. Контакты {business_phones}
            11. Ссылки {business_links}
    """
    return INSTRUCTION