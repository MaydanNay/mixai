import os
import json
import httpx
import logging
from cryptography.fernet import Fernet
from datetime import datetime, timedelta, timezone
from tenacity import retry, stop_after_attempt, wait_fixed

from src.database.db_connection import db_conn

# Meta App credentials
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not all([META_APP_ID, META_APP_SECRET, ENCRYPTION_KEY]):
    raise ValueError("Одна или несколько переменных окружения (META_APP_ID, META_APP_SECRET, ENCRYPTION_KEY) не заданы")

# Настройка шифрования
cipher = Fernet(ENCRYPTION_KEY)

async def save_whatsapp_id(
    waba_id: int | str, 
    waba_phone_number_id: str = None, 
    waba_phone_number: str = None, 
    waba_business_id: str = None
):
    try:
        result = await db_conn.execute_query("""
            INSERT INTO services.waba (
                waba_id, waba_phone_id, waba_phone_number_id, waba_phone_number, waba_business_id
            ) VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (waba_id) 
            DO UPDATE 
                SET waba_phone_number_id = EXCLUDED.waba_phone_number_id,
                    waba_phone_number = EXCLUDED.waba_phone_number,
                    waba_business_id = EXCLUDED.waba_business_id,
                    updated_at = CURRENT_TIMESTAMP
            RETURNING waba_id;
        """, params = (int(waba_id), str(waba_id), str(waba_phone_number_id), 
            str(waba_phone_number), str(waba_business_id)
        ))
        logging.info(f"Токен сохранён для waba_id {waba_id}, waba_phone_number_id {waba_phone_number_id}")
        return result
    except Exception as e:
        logging.error(f"Ошибка сохранения waba_id {waba_id}: {e}")
        raise

# Сохранение waba_access_token и expires_at в БД
async def save_whatsapp_token(
    waba_id: int | str, 
    business_id: str = None, 
    business_name: str = None, 
    agent_id: str = None,
    agent_name: str = None,
    waba_access_token: str = None, 
    waba_expires_at: int = None
):
    try:
        if not waba_access_token:
            raise ValueError("waba_access_token is required")
        
        waba_encrypted_token = cipher.encrypt(waba_access_token.encode())
        token_to_store = waba_encrypted_token.decode()
        waba_expires_at = datetime.now(timezone.utc) + timedelta(seconds=waba_expires_at)

        result = await db_conn.execute_query("""
            INSERT INTO services.waba (
                waba_id, business_id, business_name, agent_id, agent_name, waba_access_token, waba_expires_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7::timestamptz)
            ON CONFLICT (waba_id) 
            DO UPDATE 
                SET business_id = EXCLUDED.business_id,
                    agent_id = EXCLUDED.agent_id,
                    agent_name = EXCLUDED.agent_name,
                    business_name = EXCLUDED.business_name,
                    waba_access_token = EXCLUDED.waba_access_token,
                    waba_expires_at = EXCLUDED.waba_expires_at,
                    updated_at = CURRENT_TIMESTAMP
            RETURNING waba_id;
        """, params=(int(waba_id), str(business_id), str(business_name), str(agent_id), str(agent_name), token_to_store, waba_expires_at))
        logging.info(f"Токен сохранён для waba_id {waba_id}, business_id {business_id}")
        return result
    except Exception as e:
        logging.error(f"Ошибка сохранения токена для waba_id {waba_id}: {e}")
        raise


# Извлекаем waba_id, waba_phone_number_id и waba_business_id в БД
async def get_whatsapp_business(waba_id: str):
    try:
        result = await db_conn.execute_query("""
            SELECT waba_id, waba_phone_number_id, waba_business_id
            FROM services.waba
            WHERE waba_id = $1;
        """, (waba_id,))
        return result
    except Exception as e:
        logging.error(f"Ошибка при получении данных для waba_id {waba_id}: {e}")
        raise


# Обмен короткоживущего токена на долгоживущий с retry
@retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
async def refresh_whatsapp_token(short_access_token: str):
    """Обмен краткосрочного токена на долгосрочный с повторными попытками.
    """
    url = "https://graph.facebook.com/v22.0/oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": META_APP_ID,
        "client_secret": META_APP_SECRET,
        "fb_exchange_token": short_access_token,
    }
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, params=params)
    if resp.status_code != 200:
        logging.error(f"Ошибка обмена токена: {resp.text}")
        raise Exception(f"HTTP {resp.status_code}: {resp.text}")

    data = resp.json()
    return data


# Периодическое обновление токена
async def refresh_whatsapp_tokens_periodically(whatsapp_id: str, agent_id: str):
    now = datetime.now(timezone.utc)
    records = await db_conn.execute_query("""
        SELECT waba_id, waba_access_token, waba_expires_at, business_name, business_id
        FROM services.waba
        WHERE waba_id = $1;
    """, (whatsapp_id,))
    for rec in records:
        aid, enc_token, expires_at, biz_name, biz_id = rec
        if now > expires_at - timedelta(days=15):
            current = cipher.decrypt(enc_token).decode()
            refreshed = await refresh_whatsapp_token(current)
            logging.info(f"refresh_whatsapp_token {json.dumps(refreshed, indent=4,ensure_ascii=False)}")

            expires = refreshed.get("expires_in")
            if expires is None:
                expires = 60 * 60 * 24 * 60 

            await save_whatsapp_token(
                waba_id=aid,
                business_id=biz_id,
                business_name=biz_name,
                agent_id=agent_id,
                waba_access_token=refreshed["access_token"],
                waba_expires_at=expires
            )
            logging.info(f"Токен обновлён для whatsapp_id {aid}, expires_in={expires}")
