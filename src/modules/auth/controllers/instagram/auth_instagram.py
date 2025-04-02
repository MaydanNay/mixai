import os
import httpx
import secrets
import logging
from cryptography.fernet import Fernet
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, HTTPException, Query

from src.database.db_connection import db_conn
from src.modules.auth.controllers.instagram.send_message_instagram import send_message_user
from src.modules.auth.controllers.instagram.fetch_instagram_profile import get_instagram_profile
from src.modules.auth.controllers.instagram.refresh_token import save_instagram_token, refresh_tokens_periodically

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Переменные окружения
INSTAGRAM_APP_ID = os.getenv("INSTAGRAM_APP_ID")
INSTAGRAM_APP_SECRET = os.getenv("INSTAGRAM_APP_SECRET")
INSTAGRAM_REDIRECT_URI = os.getenv("INSTAGRAM_REDIRECT_URI")

# Временное хранилище для state (в реальном приложении рекомендуется использовать Redis или другой механизм)
state_store = {}

# INFO - {
# 'access_token': 'IGAAKi8AS9NYFBZAE84LUN2Ry16Mjh4WHJUcnp0cTFFSjZAUTjdYUTFLeFJaT09vbkdLNXZAxaWRTd01uZADZAwd0tLN3VmYUFsU1FTMVN6eDRmdUItUlZA4WjF3T05NV0tUZA1dmcUlweEU5RVZAVNm9qX0YtOHlmVEdCMnB4dnB4d05oR29SR05JQi1rUGhR', 
# 'user_id': 10026967780648289, 
# 'permissions': ['instagram_business_basic', 'instagram_business_manage_messages', 'instagram_business_content_publish', 'instagram_business_manage_insights', 'instagram_business_manage_comments']
# }
# INFO - HTTP Request: GET https://graph.instagram.com/10026967780648289?fields=id%2Cusername%2Caccount_type%2Cmedia_count&access_token=IGAAKi8AS9NYFBZAE56V2ZAhdkVkeXN4bmdEZA2x3dU5sa2lLM2NDQ2lfR19wb042dlVHOWp5T0JJZAW1jSm9XX1VlZAVJRRXNhWnZAGenJQWk41ak5TX29kcl9YNGFuR19YNDhaa3pScW1XLWk2RzNlbjc4dWhn "HTTP/1.1 200 OK"
# INFO - Информация о профиле: {'id': '10026967780648289', 'username': 'halapeniyo', 'account_type': 'BUSINESS', 'media_count': 0}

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

        # Пример вызова функции для получения списка публикаций
        # media_list = await get_instagram_media(instagram_user_id, access_token_data["access_token"])

        # Сохраняем долгосрочный токен в БД
        await save_instagram_token(auth_instagram_id, business_name, access_token, expires_in)

        user_id = "17841469658549096"
        # user_id = "1265939834295003"

        # Отправляем сообщение владельцу аккаунта
        await send_message_user(access_token, user_id, "Я успешно подключил Instagram в MixAI!")

        # Демонстрация вызова функции обновления токенов (в продакшене лучше запускать через планировщик)
        await refresh_tokens_periodically(auth_instagram_id)

        logger.info("Перенаправление на дашборд бизнеса.")
        return RedirectResponse(url="/business/dashboard", status_code=303)
