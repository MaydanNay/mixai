import os
import httpx
import secrets
import logging
from cryptography.fernet import Fernet
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, HTTPException, Query

from src.database.db_connection import db_conn

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Переменные окружения
INSTAGRAM_APP_ID = os.getenv("INSTAGRAM_APP_ID")
INSTAGRAM_APP_SECRET = os.getenv("INSTAGRAM_APP_SECRET")
INSTAGRAM_REDIRECT_URI = os.getenv("INSTAGRAM_REDIRECT_URI")

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

# Временное хранилище для state (в реальном приложении рекомендуется использовать Redis или другой механизм)
state_store = {}

# Функция сохранения токена Instagram в БД (сохраняется только долгосрочный токен)
async def save_instagram_token(auth_instagram_id: str, business_name: str, access_token: str, expires_in: int):
    # Шифруем токен перед сохранением
    encrypted_access_token = cipher.encrypt(access_token.encode())
    query = """
    INSERT INTO meta.instagram_business (auth_instagram_id, business_name, access_token, expires_in)
    VALUES ($1, $2, $3, $4)
    ON CONFLICT (auth_instagram_id) DO UPDATE 
        SET business_name = EXCLUDED.business_name,
            access_token = EXCLUDED.access_token,
            expires_in = EXCLUDED.expires_in,
            updated_at = CURRENT_TIMESTAMP
    RETURNING id;
    """
    try:
        result = await db_conn.execute_query(query, (str(auth_instagram_id), str(business_name), str(encrypted_access_token), expires_in))
        logger.info(f"Токен успешно сохранён для пользователя {auth_instagram_id} (ID записи: {result}).")
        return result
    except Exception as e:
        logger.error(f"Ошибка при сохранении токена для пользователя {auth_instagram_id}: {e}")
        raise


# Асинхронная функция для получения долгосрочного токена на основе короткоживущего токена
async def get_long_lived_token(access_token: str):
    url = "https://graph.instagram.com/access_token"
    params = {
        "grant_type": "ig_exchange_token",
        "client_secret": INSTAGRAM_APP_SECRET,
        "access_token": access_token,
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        logger.info("Долгосрочный токен успешно получен.")
        return response.json()
    else:
        logger.error(f"Не удалось получить долгосрочный токен: {response.text}")
        return None


# Асинхронная функция для обновления долгосрочного токена
async def refresh_long_lived_token(access_token: str):
    url = "https://graph.instagram.com/refresh_access_token"
    params = {
        "grant_type": "ig_refresh_token",
        "access_token": access_token,
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        logger.info("Долгосрочный токен успешно обновлён.")
        return response.json()
    else:
        logger.error(f"Не удалось обновить долгосрочный токен: {response.text}")
        return None


# Функция для получения информации о профиле пользователя Instagram
async def get_instagram_profile(user_id: str, access_token: str):
    url = f"https://graph.instagram.com/{user_id}"
    params = {
        "fields": "id,username,account_type,media_count",
        "access_token": access_token
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        profile_data = response.json()
        logger.info(f"Информация о профиле: {profile_data}")
        return profile_data
    else:
        logger.error(f"Ошибка получения информации о профиле: {response.text}")
        return None


# Функция для получения списка публикаций пользователя Instagram (реализована, но закомментирована)
# async def get_instagram_media(user_id: str, access_token: str):
#     url = f"https://graph.instagram.com/{user_id}/media"
#     params = {
#         "fields": "id,caption,media_type,media_url,permalink,timestamp",
#         "access_token": access_token
#     }
#     async with httpx.AsyncClient() as client:
#         response = await client.get(url, params=params)
#     if response.status_code == 200:
#         media_data = response.json()
#         logger.info(f"Список публикаций: {media_data}")
#         return media_data
#     else:
#         logger.error(f"Ошибка получения публикаций: {response.text}")
#         return None



# Функция для отправки сообщения владельцу аккаунта Instagram
async def send_message_to_owner(access_token: str, message_text: str):
    user_id = "17841469658549096"
    user_id = "1265939834295003"

    url = "https://graph.instagram.com/v21.0/me/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    payload = {
        "recipient": {"id": user_id},
        "message": {"text": message_text}
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(url, headers=headers, json=payload)
    if response.status_code == 200:
        logger.info("Сообщение отправлено успешно.")
    else:
        logger.error(f"Ошибка отправки сообщения: {response.status_code} {response.text}")


# Функция, которая периодически проверяет и обновляет токены
# (В продакшене следует использовать планировщик, например, APScheduler или Celery)
async def refresh_tokens_periodically(auth_instagram_id):
    query = "SELECT auth_instagram_id, access_token, expires_in FROM meta.instagram_business WHERE auth_instagram_id = $1;"
    try:
        tokens = await db_conn.execute_query(query, (str(auth_instagram_id),))
        for token in tokens:
            auth_instagram_id, encrypted_token, expires_in = token

            # Если осталось менее 15 дней, обновляем токен
            if expires_in < 15 * 24 * 60 * 60:
                access_token = cipher.decrypt(encrypted_token).decode()
                refreshed = await refresh_long_lived_token(access_token)
                if refreshed:
                    await save_instagram_token(
                        auth_instagram_id=auth_instagram_id,
                        access_token=refreshed["access_token"],
                        expires_in=refreshed["expires_in"]
                    )
                    logger.info(f"Токен обновлён для пользователя {auth_instagram_id}.")
    except Exception as e:
        logger.error(f"Ошибка при обновлении токенов: {e}")


# Функция для авторизации Instagram
def auth_instagram(private_router: APIRouter):
    # Эндпоинт для начала OAuth-процесса
    @private_router.get("/auth/instagram")
    def instagram_auth():
        scope = (
            "instagram_business_basic,instagram_business_manage_messages,"
            "instagram_business_manage_comments,instagram_business_content_publish,"
            "instagram_business_manage_insights"
            )
        
        state = secrets.token_urlsafe(16)
        state_store["current"] = state
        auth_url = (
            f"https://www.instagram.com/oauth/authorize"
            f"?client_id={INSTAGRAM_APP_ID}"
            f"&redirect_uri={INSTAGRAM_REDIRECT_URI}"
            f"&scope={scope}"
            f"&response_type=code"
            f"&enable_fb_login=0"
            f"&force_authentication=1"
            f"&state={state}"
        )
        logger.info("Перенаправление на страницу авторизации Instagram.")
        return RedirectResponse(auth_url)

    # Эндпоинт для обработки callback после авторизации
    @private_router.get("/auth/instagram/callback")
    async def instagram_callback(code: str = Query(None), state: str = Query(None), error: str = Query(None)):
        if error:
            logger.error(f"Ошибка авторизации: {error}")
            raise HTTPException(status_code=400, detail=f"Ошибка авторизации: {error}")
        if not code:
            logger.error("Код авторизации не получен.")
            raise HTTPException(status_code=400, detail="Не получен код авторизации")

        stored_state = state_store.get("current")
        if not state or state != stored_state:
            logger.error("Неверный или отсутствующий параметр state.")
            raise HTTPException(status_code=400, detail="Неверный или отсутствующий параметр state")
        
        # Удаляем state после проверки
        state_store.pop("current", None)

        token_url = "https://api.instagram.com/oauth/access_token"
        payload = {
            "client_id": INSTAGRAM_APP_ID,
            "client_secret": INSTAGRAM_APP_SECRET,
            "grant_type": "authorization_code",
            "redirect_uri": INSTAGRAM_REDIRECT_URI,
            "code": code,
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(token_url, data=payload)
        if response.status_code != 200:
            logger.error(f"Не удалось получить Access Token: {response.text}")
            raise HTTPException(status_code=response.status_code, detail="Не удалось получить Access Token")

        token_data = response.json()
        logger.info(token_data)
        
        # Получаем долгосрочный токен на основе короткоживущего токена
        access_token_data = await get_long_lived_token(token_data["access_token"])
        if not access_token_data:
            logger.error("Не удалось получить долгосрочный токен.")
            raise HTTPException(status_code=500, detail="Не удалось получить долгосрочный токен")

        auth_instagram_id = token_data.get("user_id", "")
        access_token = access_token_data["access_token"]
        expires_in = access_token_data["expires_in"]

        # Получаем информацию о профиле пользователя Instagram
        profile_info = await get_instagram_profile(auth_instagram_id, access_token)
        business_name = profile_info.get("username")

        # INFO - {'id': '9653126878086230', 'username': 'themixai', 'account_type': 'BUSINESS', 'media_count': 5}
        
        # Пример вызова функции для получения списка публикаций
        # media_list = await get_instagram_media(instagram_user_id, access_token_data["access_token"])

        # Сохраняем долгосрочный токен в БД
        await save_instagram_token(auth_instagram_id, business_name, access_token, expires_in)

        # Отправляем сообщение владельцу аккаунта
        await send_message_to_owner(access_token, "Я успешно подключил Instagram в MixAI!")

        # Демонстрация вызова функции обновления токенов (в продакшене лучше запускать через планировщик)
        await refresh_tokens_periodically(auth_instagram_id)

        logger.info("Перенаправление на дашборд бизнеса.")
        return RedirectResponse(url="/business/dashboard", status_code=303)
