import os
import json
import logging
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.utils.parse_signed_request import parse_signed_request

# Переменные окружения
INSTAGRAM_APP_SECRET = os.getenv("INSTAGRAM_APP_SECRET")
if not INSTAGRAM_APP_SECRET:
    raise ValueError("INSTAGRAM_APP_SECRET не задан в переменных окружения")

class DataDeletionRequest(BaseModel):
    user_id: str
    confirmation_code: str

def deauth_insta(private_router: APIRouter):
    @private_router.post('/auth/instagram/deauthorize')
    async def deauthorize(request: Request):
        """Обработка деавторизации пользователя Instagram."""
        form = await request.form()
        signed_request = form.get('signed_request')
        if not signed_request:
            raise HTTPException(status_code=400, detail="signed_request отсутствует")
        
        data = parse_signed_request(signed_request, INSTAGRAM_APP_SECRET)
        user_id = data.get('user_id')
        if not user_id:
            raise HTTPException(status_code=400, detail="user_id отсутствует в signed_request")
        
        logging.info(f"user_id: {user_id}")

        # Удаляет все данные о пользователи из БД
        await db_conn.execute_query("""
            DELETE * FROM services.instagram_business 
            WHERE auth_instagram_id = $1
        """, (user_id,))
        logging.info(f"Данные удалены для user_id={user_id}")

        return Response(status_code=200)

    @private_router.post('/auth/instagram/data_deletion')
    async def data_deletion(request: Request):
        """Обработка запроса на удаление данных пользователя Instagram."""
        form = await request.form()
        signed_request = form.get('signed_request')
        if not signed_request:
            raise HTTPException(status_code=400, detail="signed_request отсутствует")
        
        data = parse_signed_request(signed_request, INSTAGRAM_APP_SECRET)
        user_id = data.get('user_id')
        confirmation_code = data.get('confirmation_code')
        if not user_id or not confirmation_code:
            raise HTTPException(status_code=400, detail="user_id или confirmation_code отсутствуют в signed_request")
        
        logging.info(f"user_id: {user_id}")

        # Удаляет все данные о пользователи из БД
        await db_conn.execute_query("""
            DELETE * FROM services.instagram_business 
            WHERE auth_instagram_id = $1
        """, (user_id,))
        logging.info(f"Данные удалены для user_id={user_id}")
        
        status_url = f"https://mxr.kz/deletion-status?user_id={user_id}"
        payload = json.dumps({
            "url": status_url,
            "confirmation_code": confirmation_code
        })
        return Response(content=payload, media_type="application/json")