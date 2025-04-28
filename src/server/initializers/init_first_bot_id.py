import os
import logging

from src.database.db_connection import db_conn

async def add_bot():
    business_id = "111"
    business_name = "Mix"
    # bot_id = "676f0fb65532f652c20a8d8a"
    bot_id = "17841469658549096"
    bot_name = "MixAI - экономим время, нервы и деньги"
    bot_service = "instagram"
    assistant_id = os.getenv('AI_consultant')
    crm = "pasiflora"
    crm_username = os.getenv('username')
    crm_password = os.getenv('password')
    telegram_token = "7642177751:AAGM9pLnvOZWOgKU6LB3QtirYjCD-ZxThlU"
    telegram_group_id = "-1002372703152"

    # Запрос для таблицы bots.bots
    query_bots = """
        INSERT INTO bots.bots (
            business_id, business_name, bot_id, bot_service, assistant_id, assistant_name, crm
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (bot_id) DO UPDATE 
        SET assistant_id = EXCLUDED.assistant_id,
            crm = EXCLUDED.crm
    """

    # Запрос для таблицы services.bot_crm
    query_bot_crm = """
        INSERT INTO services.bot_crm (
            business_id, business_name, bot_id, bot_name, crm, crm_username, crm_password
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (bot_id) DO UPDATE 
        SET crm = EXCLUDED.crm,
            crm_username = EXCLUDED.crm_username,
            crm_password = EXCLUDED.crm_password;
    """
    
    # Запрос для таблицы services.bot_telegram
    query_bot_telegram = """
        INSERT INTO services.bot_telegram (
            business_id, business_name, bot_id, telegram_token, telegram_group_id
        ) VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (bot_id) DO UPDATE
        SET telegram_token = EXCLUDED.telegram_token,
            telegram_group_id = EXCLUDED.telegram_group_id;
    """
    
    try:
        # Выполняем запрос для bots.bots
        await db_conn.execute_query(
            query_bots,
            params=(business_id, business_name, bot_id, bot_service, assistant_id, bot_name, crm),
            fetch=False
        )
        
        # Выполняем запрос для services.bot_crm
        await db_conn.execute_query(
            query_bot_crm,
            params=(business_id, business_name, bot_id, bot_name, crm, crm_username, crm_password),
            fetch=False
        )

        # Выполняем запрос для services.bot_telegram_data
        await db_conn.execute_query(
            query_bot_telegram,
            params=(business_id, business_name, bot_id, telegram_token, telegram_group_id),
            fetch=False
        )

        logging.info("Bot added successfully.")
        return bot_id, crm, crm_username, crm_password
    except Exception as e:
        logging.exception(f"Ошибка при добавлении бота в базу данных {e}")

    return bot_id, crm, crm_username, crm_password