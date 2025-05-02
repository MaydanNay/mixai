import os
import time
import logging
import requests
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException
from cryptography.fernet import Fernet
from datetime import datetime, timedelta, timezone

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.auth_whatsapp.refresh_token import refresh_whatsapp_token, save_whatsapp_token

# Переменные окружения
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_REDIRECT_URI = os.getenv("WHATSAPP_REDIRECT_URI")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not all([META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI, ENCRYPTION_KEY]):
    raise ValueError("Не заданы необходимые переменные окружения: META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI, ENCRYPTION_KEY")

# Настройка шифрования
cipher = Fernet(ENCRYPTION_KEY)

class TokenRequest(BaseModel):
    accessToken: str

def make_api_call(url, method='GET', headers=None, params=None, json=None, retries=3):
    """Универсальная функция для вызовов API с повторными попытками и обработкой ошибок.
    """
    for attempt in range(retries):
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params, timeout=10)
            elif method == 'POST':
                response = requests.post(url, headers=headers, json=json, timeout=10)
            else:
                raise ValueError('Unsupported method')
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            if attempt == retries - 1:
                if isinstance(e, requests.exceptions.HTTPError):
                    error_data = e.response.json()
                    error_message = error_data.get('error', {}).get('message', 'Unknown error')
                    raise HTTPException(status_code=e.response.status_code, detail=error_message)
                else:
                    raise HTTPException(status_code=500, detail=f'Network error: {str(e)}')
            time.sleep(1)

def auth_whatsapp(private_router: APIRouter):
    @private_router.post('/auth/whatsapp')
    async def connect_whatsapp(token_request: TokenRequest):
        access_token = token_request.accessToken
        if not access_token:
            raise HTTPException(status_code=400, detail='Токен доступа не предоставлен')

        # Проверка токена через Meta Graph API v22.0
        debug_url = 'https://graph.facebook.com/v22.0/debug_token'
        params = {
            'input_token': access_token,
            'access_token': f"{META_APP_ID}|{META_APP_SECRET}"
        }
        info = make_api_call(debug_url, params=params)

        data = info.get('data', {})
        if not data.get('is_valid'):
            raise HTTPException(status_code=401, detail='Недействительный токен доступа')

        # Проверка необходимых прав
        scopes = data.get('scopes', [])
        if 'whatsapp_business_management' not in scopes:
            raise HTTPException(status_code=403, detail='Отсутствуют права whatsapp_business_management')

        # Обмен краткосрочного токена на долгосрочный
        try:
            refreshed = await refresh_whatsapp_token(access_token)
            access_token = refreshed["access_token"]
            expires_in = refreshed["expires_in"]
        except Exception as e:
            logging.error(f"Не удалось обновить токен: {str(e)}")
            raise HTTPException(status_code=500, detail="Не удалось обновить токен")

        # Получение WABA ID
        waba_url = 'https://graph.facebook.com/v22.0/me/whatsapp_business_accounts'
        waba = make_api_call(waba_url, params={'access_token': access_token})
        items = waba.get('data', [])
        if not items:
            raise HTTPException(status_code=404, detail='WABA не найден')
        waba_id = items[0]['id']

        # Проверка верификации бизнеса
        biz_info = items[0].get('on_behalf_of_business_info', {})
        biz_id = biz_info.get('id')
        if not biz_id:
            raise HTTPException(status_code=500, detail='Не удалось получить ID бизнеса')
        biz_url = f'https://graph.facebook.com/v22.0/{biz_id}'
        biz = make_api_call(biz_url, params={'fields': 'verification_status', 'access_token': access_token})
        if biz.get('verification_status') != 'verified':
            raise HTTPException(status_code=403, detail='Бизнес не верифицирован')

        # Подписка приложения на события WABA
        sub_url = f'https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps'
        headers = {'Authorization': f'Bearer {access_token}'}
        make_api_call(sub_url, method='POST', headers=headers)

        # Сохранение долгосрочного токена и статуса подключения
        business_name = data.get('name')
        auth_whatsapp_id = data.get('user_id')
        if not auth_whatsapp_id:
            raise HTTPException(status_code=400, detail='Не удалось определить auth_whatsapp_id')
        await save_whatsapp_token(auth_whatsapp_id, business_name, access_token, expires_in)

        return {'success': True}