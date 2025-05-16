import json
import os
import httpx
import secrets
import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, HTTPException, Query

from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional
from src.modules.auth.instagram.fetch_instagram.fetch_instagram_profile import get_instagram_profile
from src.modules.auth.instagram.auth_instagram.refresh_token import save_instagram_token, refresh_tokens_periodically

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Переменные окружения
INSTAGRAM_APP_ID = os.getenv("INSTAGRAM_APP_ID")
INSTAGRAM_APP_SECRET = os.getenv("INSTAGRAM_APP_SECRET")
INSTAGRAM_REDIRECT_URI = os.getenv("INSTAGRAM_REDIRECT_URI")
if not all([INSTAGRAM_APP_ID, INSTAGRAM_APP_SECRET, INSTAGRAM_REDIRECT_URI]):
    raise ValueError("Не заданы необходимые переменные окружения: INSTAGRAM_APP_ID, INSTAGRAM_APP_SECRET, INSTAGRAM_REDIRECT_URI")

# Временное хранилище для state (в реальном приложении рекомендуется использовать Redis или другой механизм)
state_store = {}

async def get_long_lived_token(access_token: str):
    """Асинхронная функция для получения долгосрочного токена на основе короткоживущего токена.
    """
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


def auth_instagram(private_router: APIRouter):
    @private_router.get("/auth/instagram")
    async def instagram_auth():
        """Эндпоинт для начала OAuth-процесса
        """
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
        return RedirectResponse(auth_url)

    @private_router.get("/auth/instagram/callback")
    async def instagram_callback(code: str = Query(None), state: str = Query(None), error: str = Query(None), current_user: dict = Depends(get_current_user_optional)):
        """Эндпоинт для обработки callback после авторизации.
        """
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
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
        logger.info(f"{token_data}")
        
        # Получаем долгосрочный токен на основе короткоживущего токена
        access_token_data = await get_long_lived_token(token_data["access_token"])
        if not access_token_data:
            logger.error("Не удалось получить долгосрочный токен.")
            raise HTTPException(status_code=500, detail="Не удалось получить долгосрочный токен")

        auth_instagram_id = token_data.get("user_id", "")
        access_token = access_token_data["access_token"]
        expires_in = access_token_data["expires_in"]

        # Получаем информацию о профиле пользователя Instagram
        profile_info = await get_instagram_profile(access_token, auth_instagram_id)
        logger.info(f"[Auth Instagram] auth_instagram_id: {auth_instagram_id}\n\nprofile_info: {json.dumps(profile_info, indent=4, ensure_ascii=False)}\n\n")

        #  | INFO - [Auth Instagram] auth_instagram_id: 9653126878086230
        #  | profile_info: {
        #  |     "id": "9653126878086230",
        #  |     "username": "themixai",
        #  |     "account_type": "BUSINESS",
        #  |     "media_count": 5
        #  | }

        business_name = profile_info.get("username")

        # Сохраняем долгосрочный токен в БД
        await save_instagram_token(business_id, business_name, auth_instagram_id, access_token, expires_in)

        # Отправляем сообщение MixAI для подтверждения
        user_id = "1760319581499155"
        await send_message_user(access_token, user_id, "Я успешно подключил Instagram в MixAI!")

        # Демонстрация вызова функции обновления токенов (в продакшене лучше запускать через планировщик)
        await refresh_tokens_periodically(business_id, business_name, auth_instagram_id)

        logger.info("Перенаправление на дашборд бизнеса.")
        # response = RedirectResponse(url="/business/dashboard", status_code=303)
        # response.set_cookie(key="access_token_instagram", value=access_token, max_age=expires_in, httponly=True)
        # response.set_cookie(key="auth_instagram_id", value=auth_instagram_id, max_age=expires_in, httponly=True)

        html = """
            <!DOCTYPE html>
            <html>
            <head><meta charset="utf-8"></head>
            <body>
                <script>
                if (window.opener && !window.opener.closed) {
                    window.opener.location.href = '/business/instagram';
                }
                window.close();
                </script>
            </body>
            </html>
        """
        # Создаём HTMLResponse, затем через set_cookie добавляем куки
        response = HTMLResponse(content=html, status_code=200)
        response.set_cookie(
            key="access_token_instagram",
            value=access_token,
            max_age=expires_in,
            httponly=True
        )
        response.set_cookie(
            key="auth_instagram_id",
            value=auth_instagram_id,
            max_age=expires_in,
            httponly=True
        )
        return response