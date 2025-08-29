import os
import json
import logging
from pydantic import BaseModel
from cryptography.fernet import Fernet
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.utils.retry import make_api_call
from src.modules.auth.waba.waba_phone import waba_phone
from src.modules.auth.waba.auth_waba.waba_refresh_token import (
    refresh_whatsapp_token,
    save_whatsapp_token,
    save_whatsapp_id,
    get_whatsapp_business
)
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Переменные окружения
META_APP_ID = os.getenv("META_APP_ID")
META_APP_SECRET = os.getenv("META_APP_SECRET")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
WHATSAPP_SYSTEM_USER_ID = "1132215088289071"
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
if not all([META_APP_ID, META_APP_SECRET, ENCRYPTION_KEY]):
    raise ValueError("Не заданы необходимые переменные окружения: META_APP_ID, META_APP_SECRET, WHATSAPP_REDIRECT_URI, ENCRYPTION_KEY")

# Настройка шифрования
cipher = Fernet(ENCRYPTION_KEY)

class TokenRequest(BaseModel):
    code: str

async def get_whatsapp_token(waba_id: int | str) -> str:
    """Возвращает расшифрованный токен для переданного waba_id.
    Важно: используем str(waba_id) - в БД сохраняем как текст, чтобы избежать несогласованности типов.
    """
    try:
        key = int(waba_id)
        row = await db_conn.execute_query("""
            SELECT waba_access_token 
            FROM services.waba 
            WHERE waba_id = $1
        """, (key,))
        if not row:
            raise Exception(f"Токен для waba_id {waba_id} не найден")
        
        enc_token = row[0]["waba_access_token"]
        if not enc_token:
            raise Exception(f"В записи для waba_id {waba_id} нет waba_access_token")
        
        return cipher.decrypt(enc_token.encode()).decode()
    except Exception as e:
        logging.exception(f"Ошибка при получении токена для waba_id={waba_id}: {e}")
        raise


def auth_whatsapp(private_router: APIRouter):
    @private_router.post('/oauth/whatsapp/assets')
    async def save_whatsapp_assets(data: dict):
        waba_id = data.get('waba_id')
        waba_phone_number_id = data.get('phone_number_id')
        waba_business_id = data.get('business_id')

        # "waba_id": "1408406193398688",
        # "owner_business_id": "993667597882571",
        # "partner_app_id": "994026419363205"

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

        # Получаем токен для конкретного WABA
        waba_access_token = await get_whatsapp_token(waba_id)

        # Получение предоставленных данных аккаунта WhatsApp Business
        waba_info = await make_api_call(
            url = f"https://graph.facebook.com/v22.0/{waba_id}",
            params = {
                "fields": "id, name, currency, owner_business_info",
                "access_token": waba_access_token
            }
        )
        logging.info(f"\nПолучены предоставленные данные аккаунта WhatsApp Business: {json.dumps(waba_info, indent=4, ensure_ascii=False)}\n")

        # Подписка приложения на аккаунт WhatsApp Business
        subscription_waba = await make_api_call(
            url = f"https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps", 
            method = 'POST', 
            headers = { 'Authorization': f'Bearer {waba_access_token}' }
        )
        logging.info(f"\nПолучен подписка приложения на события WABA: {subscription_waba}\n")

        # Получение приложений, подписанных на аккаунт WhatsApp Business
        subscription_waba_list = await make_api_call(
            url = f"https://graph.facebook.com/v22.0/{waba_id}/subscribed_apps",
            params = { "access_token": WHATSAPP_ACCESS_TOKEN }
        )
        logging.info(f"\nПолучены все приложения события WABA на которые подписан пользователь: {subscription_waba_list}\n")

        waba_phone_number = await waba_phone(waba_id)

        # Сохраняем данные в БД
        await save_whatsapp_id(
            waba_id = waba_id, 
            waba_phone_number_id = str(waba_phone_number_id),
            waba_phone_number = str(waba_phone_number),
            waba_business_id = str(waba_business_id)
        )
        
        response = HTMLResponse(content=json.dumps({'success': True}), status_code=200)
        response.set_cookie(
            key="waba_id",
            value=int(waba_id),
            max_age=60*60*24*30,
            httponly=True,
            path='/')
        
        return response


    @private_router.post('/oauth/whatsapp')
    async def connect_whatsapp(token_request: TokenRequest, current_user: dict = Depends(get_current_entity)):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url="/business/login", status_code=303)
    
        code = token_request.code
        if not code:
            raise HTTPException(status_code=400, detail='Токен доступа не предоставлен')

        # Обмен code на короткий access_token
        data = await make_api_call(
            url = f"https://graph.facebook.com/v22.0/oauth/access_token",
            params = {
                "client_id": META_APP_ID, 
                "client_secret": META_APP_SECRET, 
                "code": code,
            }
        )
        user_short_access_token = data.get("access_token")
        if not user_short_access_token:
            raise HTTPException(400, "Не вернулся access_token при обмене кода")
        
        expires_in_short = data.get("expires_in", 3600)

        # Проверка валидности токена
        debug = await make_api_call(
            url = f"https://graph.facebook.com/v22.0/debug_token",
            params = {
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
            url = f"https://graph.facebook.com/v22.0/{WHATSAPP_SYSTEM_USER_ID}/client_whatsapp_business_accounts",
            params = {
                "fields": "id,name,currency,owner_business_info",
                "limit": 20,
                'access_token': user_access_token})
        items_biz = waba_list.get('data', [])
        if not items_biz:
            raise HTTPException(status_code=400, detail='У вас нет связанного Business Manager. Создайте его в Meta Business Manager.')
        logging.info(f"Получен Business Manager ID: {json.dumps(items_biz, indent=4, ensure_ascii=False)}")

        waba_id = items_biz[0]['id']

        # Берём agent_id из БД
        rows = await db_conn.execute_query("""
            SELECT agent_id, agent_name
            FROM role.businesses 
            WHERE business_id = $1
        """, params=(business_id,))
        agent_id = rows[0]["agent_id"]
        agent_name = rows[0]["agent_name"]
        if not agent_id:
            return RedirectResponse(url="/business/login", status_code=303)
        
        logging.info(f"[] agent_id {agent_id}")

        # Сохранение токена в БД
        await save_whatsapp_token(
            waba_id = waba_id,
            business_id = business_id,
            agent_id = agent_id,
            agent_name = agent_name,
            waba_access_token = str(user_access_token), 
            waba_expires_at = expires_in_short
        )
        logging.info(f"Данные для сохранения токена: {waba_id}")
        
        response = HTMLResponse(content=json.dumps({'success': True}), status_code=200)
        response.set_cookie(
            key = "waba_access_token",
            value = user_access_token,
            max_age = 60*60*24*30,
            httponly = True,
            path='/'
        )
        
        return response