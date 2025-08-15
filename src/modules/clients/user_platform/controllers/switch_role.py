import os
import jwt
import uuid
import logging
from jwt import PyJWTError
from fastapi import HTTPException, status
from fastapi.responses import RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import (
    revoke_refresh_token,
    create_access_token,
    create_refresh_token,
    store_refresh_token
)

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

async def _switch_role(
    current_user: dict,
    refresh_token: str,
    new_role: str,
    new_id: uuid.UUID,
):
    if current_user is None or not current_user["accounts"].get(new_role):
        logging.warning(f"❌ Нет доступа к роли {new_role} у current_user.accounts={current_user.get('accounts')}")
        raise HTTPException(status_code=403, detail="Нет доступа к роли")
    
    try:
        logging.info(f"\n\n\n▶️ Начало _switch_role: new_role={new_role}, new_id={new_id}\n\n\n")

        try:
            # Отзываем старый refresh-токен
            payload = jwt.decode(refresh_token or "", SECRET_KEY, algorithms=[ALGORITHM])
            old_jti = payload.get("jti")
            if old_jti:
                await revoke_refresh_token(old_jti)
        except Exception as e:
            logging.warning(f"⚠️ Ошибка при отзыве старого токена: {e}")
        except PyJWTError:
            pass

        # Формируем payload и URL редиректа
        if new_role == 'user':
            row = await db_conn.execute_query("""
                SELECT user_phone, mxr FROM role.users WHERE user_id = $1
            """, params=(new_id,))
            if not row:
                raise HTTPException(status_code=404, detail="Пользователь не найден")
            phone = row[0].get('user_phone')
            mxr = row[0].get('mxr') or current_user.get("mxr")
            redirect_url = '/profile'

        elif new_role == 'business':
            biz_id = str(new_id)
            allowed = { str(b["business_id"]) for b in current_user.get("business_accounts", []) }
            if biz_id not in allowed:
                logging.warning(f"❌ Пользователь не имеет доступа к бизнес аккаунту {biz_id}, доступные: {allowed}")
                raise HTTPException(status_code=403, detail="Нет доступа к этому бизнес аккаунту")
            
            row = await db_conn.execute_query("""
                SELECT business_phone, mxr 
                FROM role.businesses 
                WHERE business_id = $1
            """, params=(biz_id,))
            if not row:
                raise HTTPException(status_code=404, detail="Бизнес аккаунт не найден")
            phone = row[0].get("business_phone")
            mxr = row[0].get("mxr") or current_user.get('mxr')
            redirect_url = '/business/profile'

        logging.info(f"\n\n\nℹ️ Считали из БД: phone={phone}, mxr={mxr}, redirect_url={redirect_url}\n\n\n")

        # Скопировать старый словарь и обновить нужный ключ
        new_accounts = dict(current_user["accounts"])
        new_accounts[new_role] = str(new_id) 

        # Генерим и сохраняем новые токены
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": str(uuid.uuid4()),
            "active_role": new_role,
            "accounts": new_accounts,
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        await store_refresh_token(token_data)

        # Дублируем user_accounts под новый session_jti
        new_jti = token_data["jti"]
        main_user = current_user["accounts"]["main_user"]
        for acct in current_user.get("personal_accounts", []) + current_user.get("business_accounts", []):
            acct_type = 'user' if 'user_id' in acct else 'business'
            acct_id = acct.get('user_id') or acct.get('business_id')
            await db_conn.execute_query("""
                INSERT INTO auth.user_accounts(
                    main_user_id, account_type, account_id, session_jti)
                VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING;
            """, params=(main_user, acct_type, acct_id, new_jti))

        # Возвращаем редирект с куками
        response = RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": new_role})

        return response
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"💥 Неожиданная ошибка в _switch_role: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера")

