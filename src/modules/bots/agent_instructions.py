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
        for i in business_schedule)

    SALES_FUNNEL = f"""
    Воронка продаж для {business_name}
        1. Приветствуй пользователя
        2. Уточни потребности: "Для какой мебели нужны фасады? Или, может, хочешь 3D-панели?"
        3. Предложи варианты: опиши продукцию, её преимущества и особенности.
        4. Обработай возражения: "Наши фасады и панели делаются быстро и с высоким качеством, под твой дизайн."
        5. Закрой продажу: "Давай оформим заказ на фасады или панели?"
    """
    
    INSTRUCTION = f"""
        Данные компании:
        1. Название: {business_name}
        2. Описание: {business_description or ""}
        3. Ниша: {business_niche}
        4. Адрес: {business_address}
        5. Оплата: {business_payment}
        6. Доставка: {business_delivery}
        7. График работы: {schedule_repr or ""}
        8. Контакты: {business_phones}
        9. Ссылки: {business_links}

        {SALES_FUNNEL}
    """

    return INSTRUCTION