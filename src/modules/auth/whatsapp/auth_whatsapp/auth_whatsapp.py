import os
import json
import hmac
import httpx
import base64
import hashlib
import asyncio
import logging
from pydantic import BaseModel
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.auth_whatsapp.refresh_token import refresh_whatsapp_token, save_whatsapp_token, save_whatsapp_id, get_whatsapp_business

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
    code: str

class DataDeletionRequest(BaseModel):
    user_id: str
    confirmation_code: str
    timestamp: int

def parse_signed_request(signed_request: str, secret: str) -> dict:
    """Разбираем signed_request от Facebook (Deauthorize Callback).
    """
    sig_encoded, payload_encoded = signed_request.split('.', 1)

    # Восстанавливаем Base64 paddings
    sig = base64.urlsafe_b64decode(sig_encoded + '=' * (-len(sig_encoded) % 4))
    payload = base64.urlsafe_b64decode(payload_encoded + '=' * (-len(payload_encoded) % 4))
    data = json.loads(payload)

    # Проверяем HMAC-SHA256
    expected = hmac.new(secret.encode(), payload_encoded.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(status_code=400, detail="Invalid signed_request")
    return data

async def make_api_call(url, method='GET', headers=None, params=None, json=None, retries=3):
    """Универсальная функция для асинхронных вызовов API с повторными попытками.
    """
    async with httpx.AsyncClient() as client:
        for attempt in range(retries):
            try:
                if method == 'GET':
                    response = await client.get(url, headers=headers, params=params, timeout=10)
                elif method == 'POST':
                    response = await client.post(url, headers=headers, json=json, timeout=10)
                else:
                    raise ValueError('Unsupported method')
                response.raise_for_status()
                return response.json()
            except httpx.RequestError as e:
                if attempt == retries - 1:
                    if isinstance(e, httpx.HTTPStatusError):
                        error_data = e.response.json()
                        error_message = error_data.get('error', {}).get('message', 'Unknown error')
                        raise HTTPException(status_code=e.response.status_code, detail=error_message)
                    else:
                        raise HTTPException(status_code=500, detail=f'Network error: {str(e)}')
                await asyncio.sleep(1)


def auth_whatsapp(private_router: APIRouter):
    @private_router.post('/oauth/whatsapp/assets')
    async def save_whatsapp_assets(data: dict):
        waba_id = data.get('waba_id')
        phone_number_id = data.get('phone_number_id')
        logging.info(data)
        # await save_whatsapp_id(waba_id, phone_number_id)
        logging.info(f"Получены данные: waba_id={waba_id}, phone_number_id={phone_number_id}")
        return {'success': True}

    @private_router.post('/oauth/whatsapp')
    async def connect_whatsapp(token_request: TokenRequest):
        code = token_request.code
        if not code:
            raise HTTPException(status_code=400, detail='Токен доступа не предоставлен')

        # Обмен code на короткий access_token
        url = "https://graph.facebook.com/v22.0/oauth/access_token"
        params = {
            "client_id": META_APP_ID,
            "client_secret": META_APP_SECRET,
            "code": code,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                logging.error(f"Ошибка обмена токена: {resp.text}")
                raise HTTPException(status_code=resp.status_code, detail=f"Ошибка обмена токена: {resp.text}")
        data = resp.json()
        logging.info(f"refresh_whatsapp_token {json.dumps(data, indent=4,ensure_ascii=False)}")

        current_access_token = data.get("access_token")
        expires_in_short  = data.get("expires_in", 3600)
        logging.info(f"[exchange_code] token: {current_access_token}, expires_in: {expires_in_short}")
        if not current_access_token:
            raise HTTPException(400, "Не вернулся access_token при обмене кода")
    
        # Проверка токена через Graph API
        debug_url = 'https://graph.facebook.com/v22.0/debug_token'
        params = {
            'input_token': current_access_token,
            'access_token': f"{META_APP_ID}|{META_APP_SECRET}"
        }
        debug = await make_api_call(debug_url, params=params)
        data_debug = debug.get("data", {})
        if not data_debug.get("is_valid"):
            raise HTTPException(401, "Недействительный токен доступа")

        # Обязательный scope для WhatsApp Business Management API
        scopes = data_debug.get('scopes', [])
        if 'whatsapp_business_management' not in scopes:
            raise HTTPException(status_code=403, detail='Отсутствуют права whatsapp_business_management')

        # Обмен краткосрочного токена на долгосрочный
        try:
            refreshed = await refresh_whatsapp_token(current_access_token)
            logging.info(f"refresh_whatsapp_token {json.dumps(refreshed, indent=4,ensure_ascii=False)}")
            access_token = refreshed.get("access_token")
        except Exception as e:
            logging.error(f"Не удалось обновить токен: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Не удалось обновить токен: {str(e)}")

        # Получение WABA ID
        waba_url = 'https://graph.facebook.com/v22.0/me/whatsapp_business_accounts'
        waba = await make_api_call(waba_url, params={'access_token': current_access_token})
        items = waba.get('data', [])
        if not items:
            raise HTTPException(status_code=404, detail='WABA не найден')
        
        logging.info(f"items: {json.dumps(items, indent=4, ensure_ascii=False)}")
        waba_id = items[0]['id']

        # Проверка верификации бизнеса
        biz_info = items[0].get('on_behalf_of_business_info', {})
        biz_id = biz_info.get('id')
        if not biz_id:
            raise HTTPException(status_code=500, detail='Не удалось получить ID бизнеса')

        biz_url = f'https://graph.facebook.com/v22.0/{biz_id}'
        biz = await make_api_call(biz_url, params={'fields': 'verification_status', 'access_token': access_token})
        if biz.get('verification_status') != 'verified':
            raise HTTPException(status_code=403, detail='Бизнес не верифицирован')

        # Подписка приложения на события WABA
        sub_url = f'https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps'
        headers = {'Authorization': f'Bearer {access_token}'}
        await make_api_call(sub_url, method='POST', headers=headers)

        # Получение имени бизнеса
        auth_whatsapp_id = data.get('user_id')
        if not auth_whatsapp_id:
            raise HTTPException(status_code=400, detail='Не удалось определить auth_whatsapp_id')
        
        try:
            user_url = f'https://graph.facebook.com/v22.0/{auth_whatsapp_id}'
            user_info = await make_api_call(user_url, params={'access_token': access_token})
            business_name = user_info.get('name')
            if not business_name:
                raise ValueError("Не удалось получить имя бизнеса")
            
            logging.info(f"items: {json.dumps(user_info, indent=4, ensure_ascii=False)}")

        except Exception as e:
            logging.error(f"Ошибка получения имени бизнеса для auth_whatsapp_id {auth_whatsapp_id}: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Не удалось получить имя бизнеса: {str(e)}")

        # Сохранение долгосрочного токена и статуса подключения
        await save_whatsapp_token(auth_whatsapp_id, business_name, biz_id, access_token, expires_in_short)

        return {'success': True}
    
    @private_router.post('/oauth/whatsapp/deauthorize')
    async def deauthorize(request: Request):
        """Facebook шлёт form-POST с параметром signed_request,
        когда пользователь деавторизует ваше приложение. 
        Нужно распарсить, получить user_id и удалить/пометить данные.
        """
        form = await request.form()
        signed_request = form.get('signed_request')
        if not signed_request:
            raise HTTPException(status_code=400, detail="signed_request отсутствует")
        
        data = parse_signed_request(signed_request, META_APP_SECRET)
        user_id = data.get('user_id')

        # Удаление данных из БД
        query = """
            DELETE FROM services.whatsapp_business WHERE auth_whatsapp_id = $1
        """
        await db_conn.execute_query(query, (user_id,))
        logging.info(f"Данные удалены для user_id={user_id}")
        
        return Response(status_code=200)

    @private_router.post('/oauth/whatsapp/data_deletion')
    async def data_deletion(req: DataDeletionRequest):
        """Обработка запроса пользователя на удаление его данных.
        Facebook ожидает строго такой JSON-ответ:
        { url: '<url>', confirmation_code: '<code>' }
        без кавычек вокруг ключей и со значениями в одинарных кавычках. 
        """
        uid = req.user_id
        code = req.confirmation_code

        # Удаление данных из БД
        query = """
            DELETE FROM services.whatsapp_business WHERE auth_whatsapp_id = $1
        """
        await db_conn.execute_query(query, (uid,))
        logging.info(f"Данные удалены для user_id={uid}")

        # URL, где пользователь может проверять статус удаления
        status_url = f"https://mxr.kz/deletion-status?user_id={uid}"

        # Формируем ответ в формате, ожидаемом Facebook
        payload = f"{{ url: '{status_url}', confirmation_code: '{code}' }}"
        return Response(content=payload, media_type="application/json")