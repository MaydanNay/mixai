import os
import secrets
import requests
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse, JSONResponse

# Получаем настройки из переменных окружения
INSTAGRAM_APP_ID = os.getenv("INSTAGRAM_APP_ID")
INSTAGRAM_APP_SECRET = os.getenv("INSTAGRAM_APP_SECRET")
INSTAGRAM_REDIRECT_URI = os.getenv("INSTAGRAM_REDIRECT_URI")

# Временное хранилище для state
state_store = {}

def auth_instagram(private_router: APIRouter):
    # GET для начала OAuth-процесса
    @private_router.get("/auth/instagram")
    def instagram_auth():
        # Определяем необходимые разрешения (scopes) для Instagram Business Login
        scope = "instagram_business_basic,instagram_business_manage_messages,instagram_business_manage_comments,instagram_business_content_publish,instagram_business_manage_insights"        
        
        # Генерируем параметр state для защиты от CSRF-атак
        state = secrets.token_urlsafe(16)
        
        # Сохраняем state для последующей проверки
        state_store["current"] = state

        # Формируем URL авторизации, соответствующий предоставленной ссылке
        auth_url = (
            f"https://www.instagram.com/oauth/authorize"
            f"?client_id={INSTAGRAM_APP_ID}"
            f"&redirect_uri={INSTAGRAM_REDIRECT_URI}"
            f"&scope={scope}"
            f"&response_type=code"
            f"&enable_fb_login=0"           # Отключаем вход через Facebook
            f"&force_authentication=1"      # Требуем повторной аутентификации
            f"&state={state}"               # Защита от CSRF
        )
        return RedirectResponse(auth_url)

    # Callback-эндпоинт для обработки редиректа после авторизации
    @private_router.get("/auth/instagram/callback")
    def instagram_callback(code: str = Query(None), state: str = Query(None), error: str = Query(None)):
        if error:
            raise HTTPException(status_code=400, detail=f"Ошибка авторизации: {error}")
        if not code:
            raise HTTPException(status_code=400, detail="Не получен код авторизации")
        
        # Проверяем state для защиты от CSRF
        stored_state = state_store.get("current")
        if not state or state != stored_state:
            raise HTTPException(status_code=400, detail="Неверный или отсутствующий параметр state")
        # Очищаем state после проверки
        state_store.pop("current", None)

        # Обмениваем код на краткосрочный токен
        token_url = "https://api.instagram.com/oauth/access_token"
        payload = {
            "client_id": INSTAGRAM_APP_ID,
            "client_secret": INSTAGRAM_APP_SECRET,
            "grant_type": "authorization_code",
            "redirect_uri": INSTAGRAM_REDIRECT_URI,
            "code": code,
        }
        response = requests.post(token_url, data=payload)
        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail="Не удалось получить Access Token")

        token_data = response.json()

        # Пример получения долгосрочного токена
        long_lived_token = get_long_lived_token(token_data["access_token"])
        if long_lived_token:
            token_data["long_lived_access_token"] = long_lived_token["access_token"]
            token_data["expires_in"] = long_lived_token["expires_in"]

        return RedirectResponse(url=f"/business/dashboard", status_code=303)

# Функция для получения долгосрочного токена
def get_long_lived_token(short_lived_token: str):
    long_lived_url = "https://graph.instagram.com/access_token"
    params = {
        "grant_type": "ig_exchange_token",
        "client_secret": INSTAGRAM_APP_SECRET,
        "access_token": short_lived_token,
    }
    response = requests.get(long_lived_url, params=params)
    if response.status_code == 200:
        return response.json()
    return None