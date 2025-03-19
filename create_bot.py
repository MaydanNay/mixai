import os
import logging
from dotenv import load_dotenv

from database.db_connection import db_conn

# # Загрузка переменных окружения
# load_dotenv('config/.env', override=True)

async def add_bot():
    bot_id = "676f0fb65532f652c20a8d8a"
    bot_name = "MixAI - экономим время, нервы и деньги"
    bot_service = "instagram"
    assistant_id = os.getenv('AI_consultant')
    crm = "Pasiflora"
    crm_username = os.getenv('username')
    crm_password = os.getenv('password')
    telegram_token = "7642177751:AAGM9pLnvOZWOgKU6LB3QtirYjCD-ZxThlU"
    telegram_group_id = "-1002372703152"

    # Запрос для таблицы bots.bots
    query = """
        INSERT INTO bots.bots (
            bot_id, bot_name, bot_service, assistant_id, crm, crm_username, crm_password
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (bot_id) DO UPDATE 
        SET assistant_id = EXCLUDED.assistant_id,
            crm = EXCLUDED.crm,
            crm_username = EXCLUDED.crm_username,
            crm_password = EXCLUDED.crm_password;
    """
    
    # Запрос для таблицы bots.bot_telegram_data
    query2 = """
        INSERT INTO bots.bot_telegram_data (
            bot_id, telegram_token, telegram_group_id
        ) VALUES ($1, $2, $3)
        ON CONFLICT (bot_id) DO UPDATE
        SET telegram_token = EXCLUDED.telegram_token,
            telegram_group_id = EXCLUDED.telegram_group_id;
    """
    
    try:
        # Выполняем запрос для bots.bots
        await db_conn.execute_query(
            query,
            params=(bot_id, bot_name, bot_service, assistant_id, crm, crm_username, crm_password),
            fetch=False
        )
        # Выполняем запрос для bots.bot_telegram_data
        await db_conn.execute_query(
            query2,
            params=(bot_id, telegram_token, telegram_group_id),
            fetch=False
        )
        print("Bot added successfully.")
    except Exception as e:
        logging.exception("Ошибка при добавлении бота в базу данных")

# if __name__ == "__main__":
    # asyncio.run(add_bot())



# from fastapi import APIRouter, HTTPException
# from pydantic import BaseModel
# import logging

# from database.db_connection import db_conn

# router = APIRouter()

# class Bot(BaseModel):
#     bot_id: str
#     bot_name: str
#     bot_service: str
#     assistant_id: str
#     crm: str
#     crm_username: str
#     crm_password: str

# @router.post("/bots", summary="Добавление нового бота")
# async def add_bot(bot: Bot):
#     """
#     Добавляет нового бота в таблицу bots.bots.
#     """
#     query = """
#     INSERT INTO bots.bots (
#         bot_id, bot_name, bot_service, assistant_id, crm, crm_username, crm_password
#     ) VALUES ($1, $2, $3, $4, $5, $6, $7)
#     """
#     try:
#         await db_conn.execute_query(
#             query,
#             params=(
#                 bot.bot_id,
#                 bot.bot_name,
#                 bot.bot_service,
#                 bot.assistant_id,
#                 bot.crm,
#                 bot.crm_username,
#                 bot.crm_password
#             ),
#             fetch=False
#         )
#         return {"message": "Bot added successfully."}
#     except Exception as e:
#         logging.exception("Ошибка при добавлении бота в базу данных")
#         raise HTTPException(status_code=500, detail="Ошибка при добавлении бота")

# # Если хотите протестировать данный роут отдельно, можно создать FastAPI-приложение:
# if __name__ == "__main__":
#     import uvicorn
#     from fastapi import FastAPI

#     app = FastAPI()
#     app.include_router(router)
#     uvicorn.run(app, host="0.0.0.0", port=8000)