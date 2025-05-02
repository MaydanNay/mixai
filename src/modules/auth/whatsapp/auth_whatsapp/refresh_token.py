import os
import httpx
import logging
from cryptography.fernet import Fernet
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn

# Meta App credentials
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

if not all([META_APP_ID, META_APP_SECRET, ENCRYPTION_KEY]):
    raise ValueError("Одна или несколько переменных окружения (META_APP_ID, META_APP_SECRET, ENCRYPTION_KEY) не заданы")

# Сохранение access_token и expires_at в БД
async def save_whatsapp_token(auth_whatsapp_id: str, business_name: str, access_token: str, expires_in: int):
    encrypted_token = cipher.encrypt(access_token.encode())
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    query = """
        INSERT INTO services.whatsapp_business (
            auth_whatsapp_id, business_name, whatsapp_access_token, whatsapp_expires_at
        ) VALUES ($1, $2, $3, $4)
        ON CONFLICT (auth_whatsapp_id) DO UPDATE SET
            business_name = EXCLUDED.business_name,
            whatsapp_access_token = EXCLUDED.whatsapp_access_token,
            whatsapp_expires_at = EXCLUDED.whatsapp_expires_at,
            updated_at = CURRENT_TIMESTAMP
        RETURNING auth_whatsapp_id;
    """
    try:
        result = await db_conn.execute_query(query, (
            str(auth_whatsapp_id), str(business_name), str(encrypted_token), int(expires_at)
        ))
        logging.info(f"Токен сохранён для {auth_whatsapp_id}")
        return result
    except Exception as e:
        logging.error(f"Ошибка сохранения токена: {e}")
        raise

# Обмен короткоживущего токена на долгоживущий
async def refresh_whatsapp_token(current_access_token: str):
    """Обмен краткосрочного токена на долгосрочный.
    """
    url = "https://graph.facebook.com/v22.0/oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": META_APP_ID,
        "client_secret": META_APP_SECRET,
        "fb_exchange_token": current_access_token,
    }
    
    params = {
        "client_id": META_APP_ID,
        "client_secret": META_APP_SECRET,
        "grant_type": "authorization_code",
        "redirect_uri": "https://developers.facebook.com/es/oauth/callback/?business_id=1132215088289071&nonce=xWdAlcm8GF395fFgeNMpvl8QISFJX78A"
    }
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, params=params)
    if resp.status_code != 200:
        logging.error(f"Ошибка обмена токена: {resp.text}")
        raise Exception(f"HTTP {resp.status_code}: {resp.text}")

    data = resp.json()
    return data

# Периодическое обновление токена
async def refresh_whatsapp_tokens_periodically(auth_whatsapp_id: str):
    query = """
        SELECT auth_whatsapp_id, whatsapp_access_token, whatsapp_expires_at, business_name
        FROM services.whatsapp_business
        WHERE auth_whatsapp_id = $1;
    """
    records = await db_conn.execute_query(query, (auth_whatsapp_id,))
    now = datetime.now(timezone.utc)
    for rec in records:
        aid, enc_token, expires_at, biz_name = rec
        if now > expires_at - timedelta(days=15):
            current = cipher.decrypt(enc_token).decode()
            refreshed = await refresh_whatsapp_token(current)
            await save_whatsapp_token(
                auth_whatsapp_id=aid,
                business_name=biz_name,
                access_token=refreshed["access_token"],
                expires_in=refreshed["expires_in"]
            )
            logging.info(f"Токен обновлён для {aid}")