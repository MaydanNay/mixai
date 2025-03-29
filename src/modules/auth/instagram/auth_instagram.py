import os
import requests
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse, JSONResponse

# Получаем настройки из переменных окружения
INSTAGRAM_APP_ID = os.getenv("INSTAGRAM_APP_ID")         # Ваш App ID из настроек приложения Instagram
INSTAGRAM_APP_SECRET = os.getenv("INSTAGRAM_APP_SECRET")   # Ваш App Secret
INSTAGRAM_REDIRECT_URI = os.getenv("INSTAGRAM_REDIRECT_URI")  # URI для редиректа (должен быть указан в настройках приложения)

def auth_instagram(private_router: APIRouter):
    # Endpoint для начала OAuth‑процесса. Пользователь будет перенаправлен на страницу авторизации Instagram.
    @private_router.get("/auth/instagram")
    def instagram_auth():
        # Указываем необходимые разрешения (scopes) — в данном случае доступ к профилю и медиа
        scope = "user_profile,user_media"
        auth_url = (
            f"https://api.instagram.com/oauth/authorize"
            f"?client_id={INSTAGRAM_APP_ID}"
            f"&redirect_uri={INSTAGRAM_REDIRECT_URI}"
            f"&scope={scope}"
            f"&response_type=code"
        )
        return RedirectResponse(auth_url)

    # Callback-эндпоинт для обработки редиректа после авторизации.
    # Instagram перенаправит пользователя обратно на этот URI с параметром "code" (или "error", если произошла ошибка).
    @private_router.get("/auth/instagram/callback")
    def instagram_callback(code: str = Query(None), error: str = Query(None)):
        if error:
            raise HTTPException(status_code=400, detail=f"Ошибка авторизации: {error}")
        if not code:
            raise HTTPException(status_code=400, detail="Не получен код авторизации")

        # Обмениваем полученный код на Access Token, отправляя POST-запрос к Instagram API.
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
        # Пример получаемого JSON:
        # {
        #   "access_token": "IGQVJ...",
        #   "user_id": 1234567890
        # }
        return JSONResponse(content=token_data)
