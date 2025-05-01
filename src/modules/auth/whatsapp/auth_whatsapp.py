import os
import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# Переменные окружения
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_REDIRECT_URI = os.getenv("WHATSAPP_REDIRECT_URI")

if not all([META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI]):
    raise ValueError("Не заданы необходимые переменные окружения: META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI")

class TokenRequest(BaseModel):
    accessToken: str

def auth_whatsapp(private_router: APIRouter):
    @private_router.post('/auth/whatsapp')
    async def connect_whatsapp(token_request: TokenRequest):
        access_token = token_request.accessToken
        
        if not access_token:
            raise HTTPException(status_code=400, detail='Токен доступа не предоставлен')
        
        # Проверка токена через Meta API
        token_info_url = f'https://graph.facebook.com/debug_token?input_token={access_token}&access_token={META_APP_ID}|{META_APP_SECRET}'
        response = requests.get(token_info_url)
        token_info = response.json()
        
        if 'data' not in token_info or not token_info['data'].get('is_valid'):
            raise HTTPException(status_code=401, detail='Недействительный токен доступа')
        
        # Получение WhatsApp Business Account ID
        waba_url = f'https://graph.facebook.com/v22.0/me/whatsapp_business_accounts?access_token={access_token}'
        response = requests.get(waba_url)
        waba_data = response.json()
        
        if 'data' not in waba_data or not waba_data['data']:
            raise HTTPException(status_code=404, detail='WhatsApp Business Account не найден')
        
        waba_id = waba_data['data'][0]['id']
        
        # Связывание WABA с вашим приложением
        webhook_url = 'https://mxr.kz/whatsapp/business/webhook'
        subscribe_url = f'https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps'
        response = requests.post(subscribe_url, headers={'Authorization': f'Bearer {access_token}'}, json={'webhook_url': webhook_url})
        
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail='Не удалось связать WABA')
        
        # Обновление статуса в вашей системе
        user_id = token_info['data']['user_id']
        update_whatsapp_connected(user_id, True)
        
        return {'success': True}

    def update_whatsapp_connected(user_id, connected):
        # Здесь должна быть ваша логика обновления статуса в базе данных
        # Например, обновление записи в базе данных для пользователя с user_id
        pass