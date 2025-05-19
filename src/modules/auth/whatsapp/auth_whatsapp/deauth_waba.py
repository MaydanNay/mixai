import os
import json
import hmac
import base64
import hashlib
import logging
from pydantic import BaseModel
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response

from src.database.db_connection import db_conn

# Переменные окружения
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_REDIRECT_URI = os.getenv("WHATSAPP_REDIRECT_URI")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_SYSTEM_USER_ID = "1132215088289071"
if not all([META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI, ENCRYPTION_KEY]):
    raise ValueError("Не заданы необходимые переменные окружения: META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI, ENCRYPTION_KEY")

class DataDeletionRequest(BaseModel):
    user_id: str
    confirmation_code: str
    timestamp: int

def parse_signed_request(signed_request: str, secret: str) -> dict:
    """Разбираем signed_request от Facebook.
    """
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

def deauth_waba(private_router: APIRouter):
    @private_router.post('/oauth/whatsapp/deauthorize')
    async def deauthorize(request: Request):
        form = await request.form()
        signed_request = form.get('signed_request')
        if not signed_request:
            raise HTTPException(status_code=400, detail="signed_request отсутствует")
        data = parse_signed_request(signed_request, META_APP_SECRET)
        user_id = data.get('user_id')
        await db_conn.execute_query("""
                DELETE FROM services.whatsapp_business WHERE waba_id = $1
            """, (user_id,))
        logging.info(f"Данные удалены для user_id={user_id}")
        return Response(status_code=200)


    @private_router.post('/oauth/whatsapp/data_deletion')
    async def data_deletion(req: DataDeletionRequest):
        uid = req.user_id
        code = req.confirmation_code
        await db_conn.execute_query("""
                DELETE FROM services.whatsapp_business WHERE waba_id = $1
            """, (uid,))
        status_url = f"https://mxr.kz/deletion-status?user_id={uid}"
        payload = f"{{ url: '{status_url}', confirmation_code: '{code}' }}"
        return Response(content=payload, media_type="application/json")