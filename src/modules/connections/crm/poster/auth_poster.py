from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
import requests

# Замените на свои данные
APPLICATION_ID = '3972'
APPLICATION_SECRET = '5284de7de5d1fa570bf15bc5d5101b5d'
REDIRECT_URI = 'https://mxr.kz/auth/poster/callback'
ACCOUNT = 'your_account'

async def auth_poster(auth_router: APIRouter):
    @auth_router.get("/auth/poster")
    async def root():
        auth_url = f"https://{ACCOUNT}.joinposter.com/api/auth?application_id={APPLICATION_ID}&redirect_uri={REDIRECT_URI}&response_type=code"
        return RedirectResponse(auth_url)

    @auth_router.get("/auth/poster/callback")
    async def callback(request: Request):
        # Получаем параметры из запроса
        code = request.query_params.get("code")
        account = request.query_params.get("account")
        
        if not code:
            raise HTTPException(status_code=400, detail="Код авторизации не получен")
        
        # Формирование URL для запроса access_token
        token_url = f"https://{account}.joinposter.com/api/v2/auth/access_token"
        
        # Тело запроса (формат form-data)
        payload = {
            "application_id": APPLICATION_ID,
            "application_secret": APPLICATION_SECRET,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
            "code": code
        }
        
        # Отправляем POST-запрос для получения access_token
        response = requests.post(token_url, data=payload)
        
        if response.status_code == 200:
            token_data = response.json()
            return JSONResponse(content=token_data)
        else:
            raise HTTPException(status_code=response.status_code, detail=response.text)