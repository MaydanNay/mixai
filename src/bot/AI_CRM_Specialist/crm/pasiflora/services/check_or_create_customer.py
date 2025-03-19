import logging
from decimal import Decimal

from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db_cache import cache_pasiflora
from src.bot.AI_CRM_Specialist.crm.pasiflora.services.create_customer import create_customer

async def check_or_create_customer(bot_id, user_name, user_phone, user_instagram, user_gender):
    try:
        # Извлекаем кэш клиентов (ключ — номер телефона)
        cache = await cache_pasiflora.get_customers_cache()
        result = cache.get(user_phone)

        if result:
            # Если найдено несколько записей по одному номеру, выбираем первую
            customer_data = result[0] if isinstance(result, list) else result

            # Преобразование "Количество доступных бонусов" в число, если это Decimal
            points = customer_data.get("Количество доступных бонусов")
            if isinstance(points, Decimal):
                points = int(points)
            
            logging.info("Клиент найден: ID=%s, Name=%s, Phone=%s, Points=%s",
                         customer_data.get("ID"),
                         customer_data.get("Имя"),
                         customer_data.get("Номер телефона"),
                         points)
            return {
                "ID": customer_data.get("ID"),
                "Имя": customer_data.get("Имя"),
                "Номер телефона": customer_data.get("Номер телефона"),
                "Количество доступных бонусов": points
            }
        
        # Если клиент не найден, создаём его (если create_customer синхронная, используем asyncio.to_thread)
        else:
            logging.info("Клиент с телефоном %s не найден, выполняется создание...", user_phone)
            await create_customer(bot_id, user_name, user_phone, user_instagram, user_gender)
            
            if result:
                # Добавнить принудительное обновление БД и кэша
                customer_data = result[0] if isinstance(result, list) else result

                points = customer_data.get("Количество доступных бонусов")
                if isinstance(points, Decimal):
                    points = int(points)
                    
                logging.info("Новый клиент создан: ID=%s, Имя=%s, Телефон=%s, Бонусы=%s",
                             customer_data.get("ID"),
                             customer_data.get("Имя"),
                             customer_data.get("Номер телефона"),
                             points)
                return {
                    "ID": customer_data.get("ID"),
                    "Имя": customer_data.get("Имя"),
                    "Номер телефона": customer_data.get("Номер телефона"),
                    "Количество доступных бонусов" : points
                }
            else:
                logging.error("После создания клиента данные не найдены.")
                return {"error": "Не удалось извлечь данные нового клиента"}
    except Exception as e:
        logging.error("Ошибка при запросе к базе: %s", e)
        return {"error": str(e)}
