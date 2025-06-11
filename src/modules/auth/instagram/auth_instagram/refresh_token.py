import os
import httpx
import logging
from cryptography.fernet import Fernet
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

THRESHOLD = 15 * 24 * 60 * 60  # 15 дней в секундах

async def save_instagram_token(business_id: str, business_name: str, agent_id: str, auth_instagram_id: str, access_token: str, expires_in: int):
    """Функция сохранения токена Instagram в БД."""
    # Получаем aware-объект и прибавляем expires_in секунд
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    # Шифруем токен перед сохранением
    # encrypted_access_token = cipher.encrypt(access_token.encode())
    encrypted_access_token = cipher.encrypt(access_token.encode()).decode()

    try:
        result = await db_conn.execute_query("""
            INSERT INTO services.instagram_business (business_id, business_name, agent_id, auth_instagram_id, instagram_access_token, instagram_expires_at)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (auth_instagram_id) DO UPDATE 
                SET business_name = EXCLUDED.business_name,
                    agent_id = EXCLUDED.agent_id,
                    instagram_access_token = EXCLUDED.instagram_access_token,
                    instagram_expires_at = EXCLUDED.instagram_expires_at,
                    updated_at = CURRENT_TIMESTAMP
            RETURNING auth_instagram_id;
        """, (str(business_id), str(business_name), str(agent_id), str(auth_instagram_id), encrypted_access_token, expires_at))
        logging.info(f"Токен успешно сохранён для пользователя {auth_instagram_id} (ID записи: {result}).")
        return result
    except Exception as e:
        logging.error(f"Ошибка при сохранении токена для пользователя {auth_instagram_id}: {e}")
        raise



async def refresh_long_lived_token(access_token: str):
    """Асинхронная функция для обновления долгосрочного токена"""
    url = "https://graph.instagram.com/refresh_access_token"
    params = {
        "grant_type": "ig_refresh_token",
        "access_token": access_token,
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        logging.info("Долгосрочный токен успешно обновлён.")
        return response.json()
    else:
        logging.error(f"Не удалось обновить долгосрочный токен: {response.text}")
        return None
    
# (В продакшене следует использовать планировщик, например, APScheduler или Celery)
async def refresh_tokens_periodically(business_id, business_name, auth_instagram_id):
    """Функция, которая периодически проверяет и обновляет токены"""
    try:
        rows = await db_conn.execute_query("""
            SELECT agent_id, auth_instagram_id, instagram_access_token, instagram_expires_at 
            FROM services.instagram_business 
            WHERE auth_instagram_id = $1;
        """, (str(auth_instagram_id),))

        for agent_id, auth_id, encrypted_token, expires_at in rows:
            # expires_at уже datetime с tzinfo=UTC
            now = datetime.now(timezone.utc)
            if (expires_at - now).total_seconds() < THRESHOLD:
                # token = cipher.decrypt(encrypted_token).decode()
                token = cipher.decrypt(encrypted_token.encode()).decode()
                refreshed = await refresh_long_lived_token(token)
                if refreshed:
                    # сохраняем новый expires_at точно так же
                    await save_instagram_token(
                        business_id, business_name,
                        agent_id,
                        auth_id,
                        refreshed["access_token"],
                        refreshed["expires_in"]
                    )
                    logging.info(f"Токен обновлён для {auth_id}")
    except Exception as e:
        logging.error(f"Ошибка при обновлении токенов: {e}")


# async def get_access_token(auth_instagram_id):
#     query = "SELECT auth_instagram_id, access_token, expires_in FROM meta.instagram_business WHERE auth_instagram_id = $1;"
#     tokens = await db_conn.execute_query(query, (str(auth_instagram_id),))
#     if not tokens:
#         raise ValueError(f"Токен не найден для auth_instagram_id: {auth_instagram_id}")
    
#     # Извлекаем первую запись
#     row = tokens[0]
#     auth_instagram_id, encrypted_token, expires_in = row
#     logger.info(f"Зашифрованный токен: {encrypted_token}")
    
#     # Если токен получен в виде строки, преобразуем его в bytes
#     if isinstance(encrypted_token, str):
#         try:
#             # Преобразование строкового представления байтов в настоящий объект bytes
#             encrypted_token = ast.literal_eval(encrypted_token)
#         except Exception as e:
#             logger.error(f"Не удалось преобразовать токен из строки в байты: {e}")
#             raise
    
#     access_token = cipher.decrypt(encrypted_token).decode()
#     logger.info(f"Дешифрованный токен: {access_token}")
    
#     return access_token