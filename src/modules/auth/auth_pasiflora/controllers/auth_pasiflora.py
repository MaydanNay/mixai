import uuid
import asyncio
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, HTTPException, Form, Request, Cookie

from src.database.db_connection import db_conn
from src.server.initializers.init_crm import run_bot_crm_process
from src.modules.auth.auth_pasiflora.controllers.pasiflora_token import PasifloraToken

def auth_pasiflora(auth_router: APIRouter, templates: Jinja2Templates):
    @auth_router.get("/auth/pasiflora", response_class=HTMLResponse, summary="Форма ввода учетных данных Pasiflora")
    async def get_pasiflora_form(request: Request):
        return templates.TemplateResponse("pasiflora_form.html", {"request": request})

    @auth_router.post("/auth/pasiflora/start", summary="Запуск интеграции Pasiflora")
    async def start_pasiflora_integration(
        request: Request,
        crm_username: str = Form(...),
        crm_password: str = Form(...),
        business_id: str = Cookie(None)
    ):
        if not business_id:
            raise HTTPException(status_code=400, detail="business_id не найден в cookies")

        bot_id = business_id
        
        # Устанавливаем идентификатор CRM
        crm = "pasiflora"

        # Инициализируем экземпляр токена для проверки корректности данных
        token_instance = PasifloraToken(bot_id=bot_id, crm_username=crm_username, crm_password=crm_password)
        login_success = await token_instance.login()
        if not login_success:
            raise HTTPException(status_code=401, detail="Неправильные логин или пароль")

        # Обновляем данные в таблице bots.bot_crm по business_id
        update_query = """
            UPDATE bots.bot_crm
            SET bot_id = $1, crm_username = $2, crm_password = $3
            WHERE business_id = $4
        """
        params = (bot_id, crm_username, crm_password, business_id)
        try:
            await db_conn.execute_query(update_query, params, fetch=False)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Ошибка при обновлении данных в базе: {str(e)}")

        # Запускаем процесс интеграции с CRM асинхронно
        asyncio.create_task(run_bot_crm_process(bot_id, crm, crm_username, crm_password))
        return {"message": f"Интеграция для {bot_id} успешно запущена"}