import asyncio
import os
import json
import time
import httpx
import secrets
import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, HTTPException, Query

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.auth.instagram.fetch_instagram.fetch_instagram_profile import fetch_instagram_profile, get_instagram_profile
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
STATE_TTL = 300 

# async def get_long_lived_token(access_token: str):
#     """Получение долгосрочного токена на основе короткоживущего токена.
#     """
#     url = "https://graph.instagram.com/access_token"
#     params = {
#         "grant_type": "ig_exchange_token",
#         "client_secret": INSTAGRAM_APP_SECRET,
#         "access_token": access_token
#     }
#     async with httpx.AsyncClient() as client:
#         response = await client.get(url, params=params)
#     if response.status_code == 200:
#         logger.info("Долгосрочный токен успешно получен.")
#         return response.json()
#     else:
#         logger.error(f"Не удалось получить долгосрочный токен: {response.text}")
#         return None

async def get_long_lived_token(access_token: str):
    """Получение долгосрочного токена на основе короткоживущего токена.
    Пробует GET, при ошибке делает POST fallback.
    Не выводит client_secret/access_token в логах.
    """
    url = "https://graph.instagram.com/access_token"
    params = {
        "grant_type": "ig_exchange_token",
        "client_secret": INSTAGRAM_APP_SECRET,
        "access_token": access_token
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            # Пробуем GET-запрос
            resp = await client.get(url, params=params)
        except Exception as e:
            logger.error("HTTP error при GET /access_token: %s", e)
            resp = None

        if resp is not None and resp.status_code == 200:
            logger.info("Long-lived token obtained (GET).")
            return resp.json()

        # Если GET вернул ошибку - Пробуем POST-запрос
        if resp is not None:
            logger.warning("GET /access_token failed: status=%s. Попробую POST fallback.", resp.status_code)
        try:
            resp2 = await client.post(url, data=params)
        except Exception as e:
            logger.error("HTTP error при POST /access_token: %s", e)
            return None

        if resp2.status_code == 200:
            logger.info("Long-lived token obtained via POST fallback.")
            return resp2.json()

        # Маскируем тело ответа в логах, чтобы не утекли секреты
        body_preview = resp2.text
        if isinstance(body_preview, str) and len(body_preview) > 300:
            body_preview = body_preview[:300] + "...(truncated)"
        logger.error("Не удалось получить долгосрочный токен. status=%s body=%s", resp2.status_code, body_preview)
        return None




def auth_instagram(private_router: APIRouter):
    @private_router.get("/auth/instagram")
    async def instagram_auth(current_user: dict = Depends(get_current_entity)):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        logger.info(f"[auth_instagram] business_id: {business_id}")

        state = secrets.token_urlsafe(16)
        state_store[state] = {"business_id": business_id, "created": time.time()}
        scope = (
            "instagram_business_basic,"
            "instagram_business_manage_messages,"
            "instagram_business_manage_comments,"
            "instagram_business_content_publish,"
            "instagram_business_manage_insights"
        )
            
        auth_url = (
            f"https://www.instagram.com/oauth/authorize"
            f"?client_id={INSTAGRAM_APP_ID}"
            f"&redirect_uri={INSTAGRAM_REDIRECT_URI}"
            f"&scope={scope}"
            f"&response_type=code"
            # f"&enable_fb_login=0"
            # f"&force_authentication=1"
            f"&state={state}"
        )
        return RedirectResponse(auth_url)


    @private_router.get("/auth/instagram/callback")
    async def instagram_callback(
        code: str = Query(None), 
        state: str = Query(None), 
        error: str = Query(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        if error:
            logger.error(f"Ошибка авторизации: {error}")
            raise HTTPException(status_code=400, detail=f"Ошибка авторизации: {error}")
        if not code:
            logger.error("Код авторизации не получен.")
            raise HTTPException(status_code=400, detail="Не получен код авторизации")

        # stored_state = state_store.get("current")
        # if not state or state != stored_state:
        #     logger.error("Неверный или отсутствующий параметр state.")
        #     raise HTTPException(status_code=400, detail="Неверный или отсутствующий параметр state")
        
        stored = state_store.pop(state, None)
        if not state or not stored:
            logger.error("Неверный или отсутствующий параметр state.")
            raise HTTPException(status_code=400, detail="Неверный или отсутствующий параметр state")
        if time.time() - stored["created"] > STATE_TTL:
            logger.error("State истёк.")
            raise HTTPException(status_code=400, detail="State is expired")
        
        token_url = "https://api.instagram.com/oauth/access_token"
        payload = {
            "client_id": INSTAGRAM_APP_ID,
            "client_secret": INSTAGRAM_APP_SECRET,
            "grant_type": "authorization_code",
            "redirect_uri": INSTAGRAM_REDIRECT_URI,
            "code": code
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(token_url, data=payload)
            token_data = response.json()
        if response.status_code != 200:
            logger.error(f"Не удалось получить Access Token: {response.text}")
            raise HTTPException(status_code=response.status_code, detail="Не удалось получить Access Token")
        
        # Получаем долгосрочный токен на основе короткоживущего токена
        access_token_data = await get_long_lived_token(token_data["access_token"])
        if not access_token_data:
            logger.error("Не удалось получить долгосрочный токен.")
            raise HTTPException(status_code=500, detail="Не удалось получить долгосрочный токен")

        auth_instagram_id = token_data.get("user_id")
        access_token = access_token_data["access_token"]
        expires_in = access_token_data["expires_in"]

        # Получаем информацию о профиле пользователя Instagram
        profile_info = await get_instagram_profile(access_token, auth_instagram_id)
        # logger.info(f"\n\n[Auth Instagram] auth_instagram_id: {json.dumps(auth_instagram_id, indent=4, ensure_ascii=False)}")
        # logger.info(f"[get_instagram_profile] profile_info: {json.dumps(profile_info, indent=4, ensure_ascii=False)}\n\n")

        business_name = profile_info.get("username")

        # Берём agent_id из БД
        rows = await db_conn.execute_query("""
            SELECT agent_id, agent_name 
            FROM role.businesses 
            WHERE business_id = $1
        """, params=(business_id,))
        agent_id = rows[0]["agent_id"]
        agent_name = rows[0]["agent_name"]

        # Сохраняем долгосрочный токен в БД
        await save_instagram_token(business_id, business_name, agent_id, agent_name, auth_instagram_id, access_token, expires_in)

        # Демонстрация вызова функции обновления токенов (в продакшене лучше запускать через планировщик)
        try:
            asyncio.create_task(refresh_tokens_periodically(business_id, business_name, auth_instagram_id))
        except Exception:
            logger.warning("Не удалось запустить фоновую задачу обновления токенов.")

        html = """
            <!DOCTYPE html>
            <html>
                <head>
                    <meta charset="utf-8">
                </head>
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
        await set_cookies(response, {"instagram_access_token": access_token, "instagram_auth_id": auth_instagram_id})
        
        return response