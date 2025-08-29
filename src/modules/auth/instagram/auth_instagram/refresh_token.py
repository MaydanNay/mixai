import os
import httpx
import logging
from cryptography.fernet import Fernet
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    raise RuntimeError("ENCRYPTION_KEY is not set")
try:
    cipher = Fernet(ENCRYPTION_KEY)
except Exception as e:
    raise RuntimeError("ENCRYPTION_KEY invalid for Fernet") from e

THRESHOLD = 15 * 24 * 60 * 60  # 15 дней

async def save_instagram_token(
    business_id: str, 
    business_name: str, 
    agent_id: str, 
    agent_name: str, 
    auth_instagram_id: str, 
    access_token: str, 
    expires_in: int
):
    """Функция сохранения токена Instagram в БД."""
    # Получаем aware-объект и прибавляем expires_in секунд
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    # Шифруем токен перед сохранением
    encrypted_access_token = cipher.encrypt(access_token.encode()).decode()

    try:
        result = await db_conn.execute_query("""
            INSERT INTO services.instagram_business (
                business_id, business_name, agent_id, agent_name, auth_instagram_id, instagram_access_token, instagram_expires_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (auth_instagram_id) 
            DO UPDATE 
                SET 
                    business_name = EXCLUDED.business_name,
                    agent_id = EXCLUDED.agent_id,
                    agent_name = EXCLUDED.agent_name,
                    instagram_access_token = EXCLUDED.instagram_access_token,
                    instagram_expires_at = EXCLUDED.instagram_expires_at,
                    updated_at = CURRENT_TIMESTAMP
            RETURNING auth_instagram_id;
        """, (business_id, business_name, agent_id, agent_name, str(auth_instagram_id), encrypted_access_token, expires_at))
        logging.info(f"Токен успешно сохранён для пользователя {auth_instagram_id} (ID записи: {result}).")
        return result
    except Exception as e:
        logging.error(f"Ошибка при сохранении токена для пользователя {auth_instagram_id}: {e}")
        raise


# async def refresh_long_lived_token(access_token: str):
#     """Асинхронная функция для обновления долгосрочного токена"""
#     url = "https://graph.instagram.com/refresh_access_token"
#     params = {
#         "grant_type": "ig_refresh_token",
#         "access_token": access_token,
#     }
#     async with httpx.AsyncClient() as client:
#         response = await client.get(url, params=params)
#     if response.status_code == 200:
#         logging.info("Долгосрочный токен успешно обновлён.")
#         return response.json()
#     else:
#         logging.error(f"Не удалось обновить долгосрочный токен: {response.text}")
#         return None

async def refresh_long_lived_token(access_token: str):
    url = "https://graph.instagram.com/refresh_access_token"
    params = {
        "grant_type": "ig_refresh_token",
        "access_token": access_token,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url, params=params)
    if resp.status_code == 200:
        logging.info("Долгосрочный токен успешно обновлён.")
        return resp.json()
    else:
        body_preview = resp.text
        if len(body_preview) > 300:
            body_preview = body_preview[:300] + "...(truncated)"
        logging.error("Не удалось обновить долгосрочный токен: status=%s body=%s", resp.status_code, body_preview)
        return None


# (В продакшене следует использовать планировщик, например, APScheduler или Celery)
# async def refresh_tokens_periodically(business_id, business_name, auth_instagram_id):
#     """Функция, которая периодически проверяет и обновляет токены"""
#     try:
#         rows = await db_conn.execute_query("""
#             SELECT agent_id, agent_name, auth_instagram_id, instagram_access_token, instagram_expires_at 
#             FROM services.instagram_business 
#             WHERE auth_instagram_id = $1;
#         """, (str(auth_instagram_id),))

#         for agent_id, agent_name, auth_id, encrypted_token, expires_at in rows:
#             now = datetime.now(timezone.utc)
#             if (expires_at - now).total_seconds() < THRESHOLD:
#                 token = cipher.decrypt(encrypted_token.encode()).decode()
#                 refreshed = await refresh_long_lived_token(token)
#                 if refreshed:
#                     await save_instagram_token(
#                         business_id, business_name,
#                         agent_id,
#                         agent_name,
#                         auth_id,
#                         refreshed["access_token"],
#                         refreshed["expires_in"]
#                     )
#                     logging.info(f"Токен обновлён для {auth_id}")
#     except Exception as e:
#         logging.error(f"Ошибка при обновлении токенов: {e}")

async def refresh_tokens_periodically(business_id, business_name, auth_instagram_id):
    """Функция, которая периодически проверяет и обновляет токены"""
    try:
        rows = await db_conn.execute_query("""
            SELECT agent_id, agent_name, auth_instagram_id, instagram_access_token, instagram_expires_at 
            FROM services.instagram_business 
            WHERE auth_instagram_id = $1;
        """, (str(auth_instagram_id),))

        for row in rows:
            agent_id = row.get("agent_id")
            agent_name = row.get("agent_name")
            auth_id = row.get("auth_instagram_id")
            encrypted_token = row.get("instagram_access_token")
            expires_at = row.get("instagram_expires_at")

            if not encrypted_token or not expires_at:
                continue

            now = datetime.now(timezone.utc)
            if (expires_at - now).total_seconds() < THRESHOLD:
                try:
                    token = cipher.decrypt(encrypted_token.encode()).decode()
                except Exception as e:
                    logging.error("Ошибка расшифровки токена для %s: %s", auth_id, e)
                    continue

                refreshed = await refresh_long_lived_token(token)
                if refreshed and "access_token" in refreshed:
                    await save_instagram_token(
                        business_id, business_name, agent_id, agent_name, 
                        auth_id, refreshed["access_token"], refreshed.get("expires_in", 0)
                    )
                    logging.info("Токен обновлён для %s", auth_id)
    except Exception as e:
        logging.error("Ошибка при обновлении токенов: %s", e)
