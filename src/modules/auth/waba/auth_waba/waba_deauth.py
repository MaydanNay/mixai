import os
import json
import hmac
import base64
import hashlib
import logging
from pydantic import BaseModel
from cryptography.fernet import Fernet
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, HTTPException, Request, Response

from src.database.db_connection import db_conn

# Переменные окружения
META_APP_SECRET = os.getenv("META_APP_SECRET")
if not META_APP_SECRET:
    raise ValueError("META_APP_SECRET не задан в переменных окружения")

class DataDeletionRequest(BaseModel):
    user_id: str
    confirmation_code: str
    timestamp: int

def parse_signed_request(signed_request: str, secret: str) -> dict:
    """Разбираем signed_request от Instagram."""
    try:
        sig_encoded, payload_encoded = signed_request.split('.', 1)

        # Восстанавливаем Base64 paddings
        sig = base64.urlsafe_b64decode(sig_encoded + '=' * (-len(sig_encoded) % 4))
        payload = base64.urlsafe_b64decode(payload_encoded + '=' * (-len(payload_encoded) % 4))
        data = json.loads(payload)
    
        # Проверяем HMAC-SHA256
        expected = hmac.new(secret.encode(), payload_encoded.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expected):
            raise HTTPException(status_code=400, detail="Invalid signed_request")
        return data
    except Exception as e:
        logging.error(f"Error parsing signed_request: {e}")
        raise HTTPException(status_code=400, detail="Invalid signed_request")


def deauth_waba(private_router: APIRouter):
    @private_router.post('/oauth/whatsapp/deauthorize')
    async def deauthorize(request: Request):
        form = await request.form()
        signed_request = form.get('signed_request')
        if not signed_request:
            logging.warning("Missing signed_request in deauthorize request")
            raise HTTPException(status_code=400, detail="signed_request отсутствует")
        
        data = parse_signed_request(signed_request, META_APP_SECRET)
        user_id = data.get('user_id')
        if not user_id:
            logging.warning("No user_id in signed_request payload")
            raise HTTPException(status_code=400, detail="user_id отсутствует в signed_request")
    
        try:
            await db_conn.execute_query("""
                DELETE FROM services.waba 
                WHERE waba_id = $1
            """, (user_id,))
        except Exception as e:
            logging.exception(f"Ошибка при удалении данных waba для user_id={user_id}: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при удалении данных")

        logging.info(f"Данные удалены для user_id={user_id}")
        return RedirectResponse(url="/business/social-media", status_code=302)


    @private_router.post('/oauth/whatsapp/data_deletion')
    async def data_deletion(req: DataDeletionRequest):
        uid = req.user_id
        code = req.confirmation_code
        try:
            await db_conn.execute_query("""
                DELETE FROM services.waba 
                WHERE waba_id = $1
            """, (uid,))
        except Exception as e:
            logging.exception(f"Ошибка при удалении данных для data_deletion user_id={uid}: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при удалении данных")

        status_url = f"https://mxr.kz/deletion-status?user_id={uid}"
        return JSONResponse(content={"url": status_url, "confirmation_code": code}, status_code=200)