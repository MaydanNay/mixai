import uuid
import logging
from fastapi import APIRouter, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates

from src.modules.bot.models.business_data import BusinessData
from src.modules.bot.services.openai_synchronizer import OpenAIConnector
from src.modules.bot.views.utils.instructions import instructions_AI_Concultant
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional
from src.database.db_connection import db_conn

def create_assistant(bot_routes: APIRouter, templates: Jinja2Templates):
    @bot_routes.post("/business/ai/create")
    async def create_assistant(
        business_data: BusinessData, 
        request: Request, 
        current_user: dict = Depends(get_current_user_optional)
    ):
        if not current_user:
            return JSONResponse(status_code=401, content={"status": "error", "message": "Неавторизованный доступ"})
        logging.info(f"Полученные данные: {business_data.model_dump()}")

        role = current_user.get("role")
        business_id = current_user.get("business_id")
        business_name = business_data.business_name or ""
        business_access_token = current_user.get("business_access_token")

        # Генерируем уникальный идентификатор бота для каждого пользователя
        bot_id = str(uuid.uuid4())

        assistant_name = business_data.bot_name or ""
        assistant_style = business_data.bot_style or ""
        assistant_model = "gpt-4o-mini"

        if not assistant_name or not assistant_style:
            return JSONResponse(content={"status": "error", "message": "Не указано имя бота или стиль общения"})
        
        # Создаем инструкцию для ассистента
        instructions_assistant = instructions_AI_Concultant(assistant_name, assistant_style, business_data)
        
        # Создаем ассистента через внешний сервис
        connector = OpenAIConnector(None, None, None)
        assistant_id = await connector.create_assistant(assistant_name, instructions_assistant)
        
        # Обновляем данные в таблице businesses
        update_query = """
            UPDATE managers_and_businesses.businesses
            SET business_name = $1,
                business_niche = $2,
                business_description = $3,
                business_address = $4,
                business_hours = $5,
                business_days = $6,
                business_delivery = $7,
                business_payment = $8,
                business_payment_type = $9,
                business_phone_2 = $10,
                business_website = $11,
                business_instagram = $12,
                business_whatsapp = $13,
                business_telegram = $14,
                updated_at = CURRENT_TIMESTAMP
            WHERE business_id = $15;
        """
        params = (
            business_data.business_name,
            business_data.business_niche,
            business_data.business_description,
            business_data.business_address,
            business_data.business_hours,
            ",".join(business_data.business_days) if isinstance(business_data.business_days, list) else business_data.business_days,
            ",".join(business_data.business_delivery) if isinstance(business_data.business_delivery, list) else business_data.business_delivery,
            ",".join(business_data.business_payment) if isinstance(business_data.business_payment, list) else business_data.business_payment,
            ",".join(business_data.business_payment_type) if isinstance(business_data.business_payment_type, list) else business_data.business_payment_type,
            business_data.business_phone,
            business_data.business_website,
            business_data.business_instagram,
            business_data.business_whatsapp,
            business_data.business_telegram,
            current_user.get(f"{role}_id")
        )
        try:
            await db_conn.execute_query(update_query, params=params, fetch=False)
            logging.info(f"Данные для бизнеса {current_user.get(f'{role}_id')} успешно обновлены")
        except Exception as e:
            logging.exception(f"Ошибка при обновлении данных: {str(e)}")
            return JSONResponse(content={"status": "error", "message": "Ошибка при сохранении данных в таблице businesses"}, status_code=500)
        
        # Сохраняем данные в таблицу bots.bots
        insert_query = """
            INSERT INTO bots.bots (
                business_id,
                business_name,
                bot_id,
                assistant_id,
                assistant_name,
                assistant_style,
                assistant_model,
                instructions_assistant,
                bot_access_token
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            ON CONFLICT (bot_id) DO UPDATE SET
                business_id = EXCLUDED.business_id,
                business_name = EXCLUDED.business_name,
                assistant_id = EXCLUDED.assistant_id,
                assistant_name = EXCLUDED.assistant_name,
                assistant_style = EXCLUDED.assistant_style,
                assistant_model = EXCLUDED.assistant_model,
                instructions_assistant = EXCLUDED.instructions_assistant,
                bot_access_token = EXCLUDED.bot_access_token,
                updated_at = CURRENT_TIMESTAMP;
        """
        insert_params = (
            business_id,
            business_name,
            bot_id,
            assistant_id,
            assistant_name,
            assistant_style,
            assistant_model,
            instructions_assistant,
            business_access_token
        )
        try:
            await db_conn.execute_query(insert_query, params=insert_params, fetch=False)
            logging.info(f"Данные для бота {bot_id} успешно сохранены в таблице bots.bots")
        except Exception as e:
            logging.exception(f"Ошибка при сохранении данных в таблице bots.bots: {str(e)}")
            return JSONResponse(content={"status": "error", "message": "Ошибка при сохранении данных в таблице ботов"}, status_code=500)
        
        return JSONResponse(content={"status": "success", "message": "Данные успешно сохранены"})
    
    return bot_routes
