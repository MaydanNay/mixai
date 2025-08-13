import os
import logging

from src.database.db_connection import db_conn

async def add_bot():
    mxr = "mix"
    # business_id = "111"
    business_id = "9a87bde3-e9a8-4755-8837-e5a554aa1832"
    business_name = "Mix"
    business_phone = "+70000000000"
    business_password = "maydan2000223"
    # agent_id = "17841469658549096"
    agent_id = "f3b1c6e2-4a9d-4d7a-b1c9-2e5f7a0d3b8e"
    agent_name = "MixAI - экономим время, нервы и деньги"
    agent_service = "instagram"
    crm = "pasiflora"
    crm_username = os.getenv('username')
    crm_password = os.getenv('password')
    telegram_token = "7642177751:AAGM9pLnvOZWOgKU6LB3QtirYjCD-ZxThlU"
    telegram_group_id = "-1002372703152"

    try:
        await db_conn.execute_query("""
            INSERT INTO role.businesses (
                mxr, business_id, business_name, agent_id, business_phone, business_password
            ) VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (business_id) DO UPDATE 
            SET mxr = EXCLUDED.mxr,
                business_name = EXCLUDED.business_name,
                agent_id = EXCLUDED.agent_id,
        """, params=(mxr, business_id, business_name, agent_id, business_phone, business_password,),
        fetch=False)

        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (
                business_id, business_name, agent_id, agent_service, agent_name, crm
            ) VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (agent_id) DO UPDATE 
            SET agent_id = EXCLUDED.agent_id,
                crm = EXCLUDED.crm
        """, params=(business_id, business_name, agent_id, agent_service, agent_name, crm),
        fetch=False)
        
        # Выполняем запрос для services.bot_crm
        await db_conn.execute_query("""
            INSERT INTO services.bot_crm (
                business_id, business_name, agent_id, agent_name, crm, crm_username, crm_password
            ) VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (agent_id) DO UPDATE 
            SET crm = EXCLUDED.crm,
                crm_username = EXCLUDED.crm_username,
                crm_password = EXCLUDED.crm_password;
        """, params=(business_id, business_name, agent_id, agent_name, crm, crm_username, crm_password),
        fetch=False)

        # Выполняем запрос для services.bot_telegram_data
        await db_conn.execute_query("""
            INSERT INTO services.bot_telegram (
                business_id, business_name, agent_id, telegram_token, telegram_group_id
            ) VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (agent_id) DO UPDATE
            SET telegram_token = EXCLUDED.telegram_token,
                telegram_group_id = EXCLUDED.telegram_group_id;
        """, params=(business_id, business_name, agent_id, telegram_token, telegram_group_id),
        fetch=False)

        logging.info("Bot added successfully.")
        return agent_id, crm, crm_username, crm_password
    except Exception as e:
        logging.exception(f"Ошибка при добавлении бота в базу данных {e}")

    return agent_id, crm, crm_username, crm_password