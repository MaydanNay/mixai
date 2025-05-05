import os
import json
import hmac
import httpx
import base64
import hashlib
import asyncio
import logging
import requests
from pydantic import BaseModel
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.register_whatsapp import register_whatsapp_account
from src.modules.auth.whatsapp.auth_whatsapp.refresh_token import (
    refresh_whatsapp_token,
    save_whatsapp_token,
    save_whatsapp_id,
    get_whatsapp_business,
)

# Переменные окружения
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_REDIRECT_URI = os.getenv("WHATSAPP_REDIRECT_URI")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_SYSTEM_USER_ID = "1132215088289071"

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
            except httpx.HTTPStatusError as e:
                logging.error(f"Ошибка API: {e.response.text}")
                if attempt == retries - 1:
                    error_data = e.response.json()
                    error_message = error_data.get('error', {}).get('message', 'Unknown error')
                    raise HTTPException(status_code=e.response.status_code, detail=error_message)
                await asyncio.sleep(1)


def auth_whatsapp(private_router: APIRouter):
    @private_router.post('/oauth/whatsapp/assets')
    async def save_whatsapp_assets(data: dict):
        logging.info(f"\nПолучены данные: {data}\n")

        waba_id = data.get('waba_id')
        waba_phone_number_id = data.get('phone_number_id')
        waba_business_id = data.get('business_id')

        # # Проверка верификации бизнеса
        # biz_details = await make_api_call(
        #     f"https://graph.facebook.com/v22.0/{waba_business_id}",
        #     params={
        #         'fields': 'verification_status', 
        #         'access_token': WHATSAPP_ACCESS_TOKEN
        #     }
        # )
        # logging.info(f"Получен верификации бизнеса: {biz_details}")
        # if biz_details.get('verification_status') != 'verified':
        #     raise HTTPException(status_code=403, detail='Бизнес не верифицирован')

        # Регистрируем номер телефона
        register = register_whatsapp_account(waba_phone_number_id)
        logging.info(f"register: {register}")

        # Получение предоставленных данных аккаунта WhatsApp Business
        waba_info = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/{waba_id}",
            params = {
                "fields": "id,name,currency,owner_business_info",
                "access_token": WHATSAPP_ACCESS_TOKEN
            }
        )
        logging.info(f"\nПолучены предоставленные данные аккаунта WhatsApp Business: {json.dumps(waba_info, indent=4, ensure_ascii=False)}\n")

        # Получить номера телефонов
        user_phone_number = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/{waba_id}/phone_numbers",
            params={
                "fields": "id,cc,country_dial_code,display_phone_number,verified_name,status,quality_rating,search_visibility,platform_type,code_verification_status",
                "access_token": WHATSAPP_ACCESS_TOKEN
            }
        )
        logging.info(f"\nПолучен номера телефонов: {json.dumps(user_phone_number, indent=4, ensure_ascii=False)}\n")

        # Получение шаблонов сообщений
        user_message_templates = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/{waba_id}/message_templates",
            params={
                "fields": "language,name,rejected_reason,status,category,sub_category,last_updated_time,components,quality_score",
                "limit": 50,
                "access_token": WHATSAPP_ACCESS_TOKEN
            }
        )
        logging.info(f"\nПолучен номера телефонов: {json.dumps(user_message_templates, indent=4, ensure_ascii=False)}\n")

        # Подписка приложения на аккаунт WhatsApp Business
        subscription_waba = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps", 
            method='POST', 
            headers={'Authorization': f'Bearer {WHATSAPP_ACCESS_TOKEN}'}
        )
        logging.info(f"\nПолучен подписка приложения на события WABA: {subscription_waba}\n")

        # Получение приложений, подписанных на аккаунт WhatsApp Business
        subscription_waba_list = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps",
            params={"access_token": WHATSAPP_ACCESS_TOKEN}
        )
        logging.info(f"\nПолучены все приложения события WABA на которые подписан пользователь: {subscription_waba_list}\n")

        # Сохраняем данные в БД
        await save_whatsapp_id(
            waba_id=waba_id, 
            waba_phone_number_id=str(waba_phone_number_id), 
            waba_business_id=str(waba_business_id)
        )
        return {'success': True}


    @private_router.post('/oauth/whatsapp')
    async def connect_whatsapp(token_request: TokenRequest):
        code = token_request.code
        if not code:
            raise HTTPException(status_code=400, detail='Токен доступа не предоставлен')

        # Обмен code на короткий access_token
        data = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/oauth/access_token",
            params = {
                "client_id": META_APP_ID, 
                "client_secret": META_APP_SECRET, 
                "code": code,
            }
        )
        user_short_access_token = data.get("access_token")
        expires_in_short = data.get("expires_in", 3600)
        if not user_short_access_token:
            raise HTTPException(400, "Не вернулся access_token при обмене кода")

        # Проверка валидности токена
        debug = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/debug_token",
            params={
                'input_token': user_short_access_token,
                'access_token': f"{META_APP_ID}|{META_APP_SECRET}"
            }
        )
        data_debug = debug.get('data', {})
        if not data_debug.get('is_valid'):
            raise HTTPException(401, "Недействительный токен доступа")
        logging.info(f"\nПолучен data_debug: {data_debug}\n")

        scopes = data_debug.get('scopes', [])
        if 'whatsapp_business_management' not in scopes:
            raise HTTPException(status_code=403, detail='Отсутствуют права whatsapp_business_management')

        # Обмен краткосрочного токена на долгосрочный
        refreshed = await refresh_whatsapp_token(user_short_access_token)
        user_access_token = refreshed.get("access_token")

        # Получение Business Manager ID
        waba_list = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/{WHATSAPP_SYSTEM_USER_ID}/client_whatsapp_business_accounts",
            params={
                "fields": "id,name,currency,owner_business_info",
                "limit": 20,
                'access_token': user_access_token
            }
        )
        items_biz = waba_list.get('data', [])
        if not items_biz:
            raise HTTPException(status_code=400, detail='У вас нет связанного Business Manager. Создайте его в Meta Business Manager.')
        logging.info(f"Получен Business Manager ID: {json.dumps(items_biz, indent=4, ensure_ascii=False)}")

        waba_id = items_biz[0]['id']

        # Сохранение токена
        await save_whatsapp_token(
            waba_id=waba_id, 
            waba_access_token=str(user_access_token), 
            waba_expires_at=expires_in_short)
        logging.info(f"Данные для сохранения токена: {waba_id}")

        return {'success': True}


    @private_router.post('/oauth/whatsapp/deauthorize')
    async def deauthorize(request: Request):
        deauthorize = await make_api_call(
            url=f"https://graph.facebook.com/v22.0/1088046346496287/subscribed_apps",
            params = {
                "access_token": WHATSAPP_ACCESS_TOKEN
            }
        )
        logging.info(f"Удален: {json.dumps(deauthorize, indent=4, ensure_ascii=False)}")
        
        form = await request.form()
        signed_request = form.get('signed_request')
        if not signed_request:
            raise HTTPException(status_code=400, detail="signed_request отсутствует")
        data = parse_signed_request(signed_request, META_APP_SECRET)
        user_id = data.get('user_id')
        await db_conn.execute_query("""
                DELETE FROM services.whatsapp_business WHERE auth_whatsapp_id = $1
            """, (user_id,)
        )
        logging.info(f"Данные удалены для user_id={user_id}")
        return Response(status_code=200)


    @private_router.post('/oauth/whatsapp/data_deletion')
    async def data_deletion(req: DataDeletionRequest):
        uid = req.user_id
        code = req.confirmation_code
        await db_conn.execute_query("""
                DELETE FROM services.whatsapp_business WHERE auth_whatsapp_id = $1
            """, (uid,)
        )
        status_url = f"https://mxr.kz/deletion-status?user_id={uid}"
        payload = f"{{ url: '{status_url}', confirmation_code: '{code}' }}"
        return Response(content=payload, media_type="application/json")

    return private_router
