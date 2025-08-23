import os
import json
import time
import uuid
import httpx
import asyncio
import logging
import pydantic
from typing import Optional, Dict
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.database.db_queries_history import insert_bot_customer_messages, insert_bot_customers

WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
WHA_PORT = os.getenv("WHA_PORT", "8070")
BASE_URL = f"http://{WHA_HOST}:{WHA_PORT}/wa"

class WAProfile(BaseModel):
    phone: str
    name: Optional[str] = None
    isBusiness: Optional[bool] = False
    avatarUrl: Optional[str] = None
    rawInfo: Optional[Dict] = None

try:
    from pydantic import ConfigDict
    class WhatsAppMessage(BaseModel):
        from_: str = Field(..., alias="from")
        body: str
        timestamp: int
        isGroup: bool
        model_config = ConfigDict(populate_by_name=True)
except Exception:
    class WhatsAppMessage(BaseModel):
        from_: str = Field(..., alias="from")
        body: str
        timestamp: int
        isGroup: bool
        class Config:
            allow_population_by_field_name = True
            allow_population_by_alias = True


async def download_and_store_avatar(url: str, business_id: str) -> Optional[str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return None
            ctype = r.headers.get("content-type", "image/jpeg")
            ext = ctype.split("/")[-1].split(";")[0] or "jpg"
            out_dir = "./uploads_business/wa_avatars"
            os.makedirs(out_dir, exist_ok=True)
            filename = f"wa_avatar_{business_id}.{ext}"
            path = os.path.join(out_dir, filename)
            with open(path, "wb") as f:
                f.write(r.content)
            return path
    except Exception as e:
        logging.warning("avatar download failed", exc_info=e)
        return None


def whatsapp_init(auth_router: APIRouter, templates):
    @auth_router.get("/business/whatsapp", response_class=HTMLResponse)
    async def get_whatsapp(
        request: Request, 
        whatsapp_id: str = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Инициализируем все переменные одним выражением
        error = phone = name = token = None
        user_id = str(current_user.get("business_id"))
        if user_id:
            rows = await db_conn.execute_query("""
                SELECT whatsapp_phone, whatsapp_name, whatsapp_access_token 
                FROM services.whatsapp 
                WHERE business_id = $1
            """, params=(user_id,),)
            if rows:
                phone = rows[0]["whatsapp_phone"]
                name = rows[0]["whatsapp_name"]
                token = rows[0]["whatsapp_access_token"]

        return templates.TemplateResponse("whatsapp.html", {
            "request": request, "user_id": user_id, "whatsapp_phone": phone, "whatsapp_name": name, "whatsapp_access_token": token, "error": error
        })
    
    @auth_router.get("/business/whatsapp/logout")
    async def whatsapp_logout(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity),
        whatsapp_id: str = Cookie(None),
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))

        # Удаляем запись из services.whatsapp
        await db_conn.execute_query("""
            DELETE FROM services.whatsapp 
            WHERE business_id = $1
        """, params=(business_id,), fetch=False)

        # Удаляем запись из bots.bot_customers
        await db_conn.execute_query("""
            DELETE FROM bots.bot_customers
            WHERE business_id = $1 AND service = 'whatsapp'
        """, params=(business_id,), fetch=False)

        # Удаляем запись из bots.bot_customer_messages
        await db_conn.execute_query("""
            DELETE FROM bots.bot_customer_messages
            WHERE business_id = $1 AND service = 'whatsapp'
        """, params=(business_id,), fetch=False)

        # Чистим cookie
        response = RedirectResponse("/business/social-media", status_code=302)
        response.delete_cookie(key="whatsapp_id", path="/")

        return response


    @auth_router.get("/wa/qr-status/{user_id}")
    async def qr_code(request: Request, user_id: str):
        """Проксируем GET /wa/qr-status/:userId → WhatsApp-сервер
        Возвращаем HTML с QR или делаем редирект, если уже готово.
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{BASE_URL}/qr-status/{user_id}")
        except httpx.RequestError as e:
            raise HTTPException(502, detail=f"Не удалось достучаться до WhatsApp‑сервера: {e}")
        
        # Всегда ожидаем JSON от Node.js
        if resp.status_code == 200:
            payload = resp.json()
            return payload 

        if resp.status_code == 204:
            return JSONResponse(status_code=204, content=None)
        
        raise HTTPException(resp.status_code, detail="Ошибка от WhatsApp-сервера")


    @auth_router.get("/wa/connect/{user_id}", response_class=HTMLResponse)
    async def wa_connect(request: Request, user_id: str):
        """Ждём, пока Node.js сгенерирует QR,
        затем сразу рендерим страницу с готовым qr_data_url.
        """
        for _ in range(15):
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(f"{BASE_URL}/qr-status/{user_id}")
            except httpx.RequestError:
                break

            if resp.status_code == 200:
                payload = resp.json()
                qr = payload.get("qr")
                if qr:
                    qr_data_url = qr
                    break
                else:
                    qr_data_url = None
                if payload.get("ready"):
                    return RedirectResponse(f"/wa/success/{user_id}", status_code=302)
            elif resp.status_code != 204:
                break
            await asyncio.sleep(1)

        return templates.TemplateResponse("whatsapp-qr.html", {
            "request": request, "user_id": user_id, "qr_data_url": qr_data_url or ""
        })


    @auth_router.get("/wa/status/{user_id}")
    async def status(user_id: str):
        """Проксируем GET /wa/status/:userId → WhatsApp-сервер
        Возвращаем JSON { ready: true|false }
        """
        try:
            async with httpx.AsyncClient(timeout=3.0, follow_redirects=False) as client:
                resp = await client.get(f"{BASE_URL}/status/{user_id}")
        except httpx.RequestError as e:
                logging.error("502 Bad Gateway on status", exc_info=e)
                raise HTTPException(502, detail=str(e))
        
        return Response(content=resp.content, status_code=resp.status_code, media_type="application/json")


    @auth_router.get("/wa/success/{user_id}")
    async def success_page(user_id: str):
        """Получили сигнал от клиента, что WhatsApp готов.
        Ставим cookie и перенаправляем пользователя на /business/whatsapp.
        """
        response = RedirectResponse(url="/business/whatsapp", status_code=302)
        await set_cookies(response, {"whatsapp_id": user_id})

        return response
    

    @auth_router.post("/wa/scan/{user_id}")
    async def receive_scan(request: Request, user_id: str):
        """Эндпоинт для сохранения данных сессии пользователя 
        Который успешно отсканировал QR-код.
        """
        payload = await request.json()
        session = payload.get("session")
        timestamp = payload.get("timestamp")
        try:
            await db_conn.execute_query("""
                INSERT INTO services.whatsapp (
                    business_id, session_data, session_ts, updated_at
                ) VALUES ($1, $2::jsonb, TO_TIMESTAMP($3 / 1000.0), NOW())
                ON CONFLICT (business_id) 
                DO UPDATE
                    SET session_data = EXCLUDED.session_data,
                        session_ts = EXCLUDED.session_ts,
                        updated_at = NOW();
            """, params=(user_id, json.dumps(session), timestamp), fetch=False)
            return {"status": "ok"}
        except Exception as e:
            logging.error("DB error on saving session_data", exc_info=e)
            raise HTTPException(500, detail="Ошибка сохранения данных сессии")
        





    @auth_router.post("/wa/profile/{user_id}")
    async def save_profile(
        request: Request, 
        user_id: str, 
        data: WAProfile,
    ):
        try:
            await db_conn.execute_query("""
                INSERT INTO services.whatsapp (
                    business_id, whatsapp_phone, whatsapp_name, 
                    whatsapp_is_business, whatsapp_avatar_url, whatsapp_raw, updated_at
                ) VALUES ($1, $2, $3, $4, $5, $6, NOW())
                ON CONFLICT (business_id) 
                DO UPDATE
                    SET whatsapp_phone = EXCLUDED.whatsapp_phone,
                        whatsapp_name = EXCLUDED.whatsapp_name,
                        whatsapp_is_business = EXCLUDED.whatsapp_is_business,
                        whatsapp_avatar_url = EXCLUDED.whatsapp_avatar_url,
                        whatsapp_raw = EXCLUDED.whatsapp_raw,
                        updated_at = NOW();
            """, params=(user_id, str(data.phone), data.name, data.isBusiness, data.avatarUrl,
                    json.dumps(data.rawInfo) if data.rawInfo else None), fetch=False)
            
            # Скачать аватар и обновить локальный путь
            if data.avatarUrl:
                local = await download_and_store_avatar(data.avatarUrl, user_id)
                if local:
                    await db_conn.execute_query("""
                        UPDATE services.whatsapp
                            SET whatsapp_avatar_local = $2, 
                                updated_at = NOW()
                        WHERE business_id = $1;
                    """, params=(user_id, local), fetch=False)
            return {"status": "ok"}
        except Exception as e:
            logging.error("DB error on saving session_data", exc_info=e)
            raise HTTPException(500, detail="Ошибка сохранения данных сессии")


    @auth_router.post("/wa/contacts/{user_id}")
    async def save_contacts(user_id: str, data: dict):
        contacts = data.get("contacts", [])
        # logging.info(f"\n\n\n\n\n===== Контакты от WhatsApp \n\n\n {contacts} \n ===== \n\n\n\n\n")
        
        try:
            await db_conn.execute_query("""
                UPDATE services.whatsapp
                    SET whatsapp_contacts = $2::jsonb, 
                        updated_at = NOW()
                WHERE business_id = $1;
            """, params=(user_id, json.dumps(contacts)), fetch=False)
        except Exception as e:
            logging.error("DB error on saving contacts", exc_info=e)
            raise HTTPException(500, detail="Ошибка при сохранении списка контактов в БД")
        
        # Теперь размапим и сохраним в contacts.contact_list
        processed = 0
        for c in contacts:
            try:
                raw_phone = c.get("raw_phone") or c.get("phone") or None
                if not raw_phone:
                    continue

                # Нормализуем телефон: оставляем только цифры
                phone = ''.join(ch for ch in str(raw_phone) if ch.isdigit())
                if not phone:
                    continue

                contact_id = c.get("id")
                name = c.get("name")
                is_business = bool(c.get("isBusiness"))
                avatar = c.get("avatarUrl")
                raw = c.get("raw") if c.get("raw") is not None else c

                await db_conn.execute_query("""
                    INSERT INTO contacts.contact_list (
                        business_id, service, contact_id, phone, raw_phone, name, 
                        is_business, avatar_url, wa_raw, created_at, updated_at
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, NOW(), NOW())
                    ON CONFLICT (business_id, phone) 
                    DO UPDATE
                        SET service = EXCLUDED.service,
                            contact_id = EXCLUDED.contact_id,
                            raw_phone = EXCLUDED.raw_phone,
                            name = EXCLUDED.name,
                            is_business = EXCLUDED.is_business,
                            avatar_url = EXCLUDED.avatar_url,
                            wa_raw = EXCLUDED.wa_raw,
                            updated_at = NOW();
                """, params=(user_id, "whatsapp", contact_id, phone, raw_phone, name, is_business, avatar, json.dumps(raw)), fetch=False)
                processed += 1
            except Exception:
                logging.exception("[save_contacts] error saving contact")
                continue
        return {"status": "ok", "contacts_saved": processed}
    

    @auth_router.post("/wa/message/{user_id}")
    async def message(user_id: str, msg: WhatsAppMessage):
        """Эндпоинт для получения сообщений от WhatsApp."""
        # logging.info(f"\n\n\n\n\n===== Сообщений от WhatsApp \n\n\n {msg} \n ===== \n\n\n\n\n")
        
        # await db_conn.execute_query("""
        #     INSERT INTO services.whatsapp (user_id, sender, content, ts, is_group)
        #     VALUES ($1,$2,$3,TO_TIMESTAMP($4),$5)
        # """, params=(user_id, msg.from_, msg.body, msg.timestamp, msg.isGroup), fetch=False)

        return {"status":"ok"}
    









    @auth_router.post("/wa/chats/{user_id}")
    async def receive_chats(
        request: Request, 
        user_id: str, 
        payload: dict,
    ):
        """Ожидает JSON: { "chats": [ { threadId, isGroup, name, phone, lastMessage, unreadCount }, ... ] }
        Для каждого чата выполняет insert_bot_customers (упрощённо).
        """
        chats = payload.get("chats", []) or []
        try:
            await db_conn.execute_query("""
                UPDATE services.whatsapp
                    SET whatsapp_chats = $2::jsonb, 
                        updated_at = NOW()
                WHERE business_id = $1;
            """, params=(user_id, json.dumps(chats)), fetch=False)
            return {"status": "ok"}
        except Exception as e:
            logging.error("DB error on saving contacts", exc_info=e)
            raise HTTPException(500, detail="Ошибка при сохранении списка контактов в БД")
    

    @auth_router.post("/wa/chats/import/{user_id}")
    async def import_chats(
        request: Request, 
        user_id: str, 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        try:
            rows = await db_conn.execute_query("""
                SELECT whatsapp_chats, whatsapp_chat_history, 
                    whatsapp_phone, whatsapp_name, whatsapp_access_token
                FROM services.whatsapp 
                WHERE business_id = $1
            """, params=(user_id,))
            if rows:
                chats = rows[0].get("whatsapp_chats")
                histories = rows[0].get("whatsapp_chat_history")
                business_name = rows[0].get("whatsapp_name")
                stored_phone = rows[0].get("whatsapp_phone")
                access_token = rows[0].get("whatsapp_access_token")
            else:
                chats = []
                histories = []
                business_name = ''
                stored_phone = None
                access_token = None
        except Exception:
            logging.exception("Error reading services.whatsapp")
            chats = []
            histories = []
            business_name = ''
            stored_phone = None
            access_token = None

        processed_chats = 0
        for ch in chats:
            try:
                customer_id = ch.get("phone") or ch.get("threadId")
                customer_name = ch.get("name") or None
                last_msg = ch.get("lastMessage") or {}
                customer_avatar = None
            
                # Ищем уже существующий thread_id
                rows_thread = await db_conn.execute_query('''
                    SELECT thread_id, business_name
                    FROM bots.bot_customers
                    WHERE business_id = $1 AND customer_id = $2
                    ORDER BY 
                        created_at DESC
                    LIMIT 1
                ''', params=(user_id, customer_id), fetch=True)
                if rows_thread and rows_thread[0].get("thread_id"):
                    thread_id = str(rows_thread[0]["thread_id"])
                    if rows_thread and rows_thread[0].get("business_name"):
                        business_name = rows_thread[0].get("business_name")
                else:
                    thread_id = str(uuid.uuid4())
                
                # Сохраняем в БД
                await insert_bot_customers(
                    business_id = user_id,
                    business_name = business_name,
                    agent_id = None,
                    agent_name = None,
                    service = "whatsapp",
                    access_token = access_token,
                    phone_id = stored_phone,
                    thread_id = thread_id,
                    customer_id = customer_id,
                    customer_name = customer_name,
                    customer_message = last_msg,
                    customer_avatar = customer_avatar
                )
                processed_chats += 1
            except Exception:
                logging.exception("[receive_chats] error on processing chat")
                continue

        processed_messages = 0
        for h in histories:
            try:
                customer_id = h.get("customer_id") or h.get("threadId")
                messages = h.get("messages") or []

                # Ищем уже существующий thread_id
                rows_thread = await db_conn.execute_query('''
                    SELECT thread_id, business_name
                    FROM bots.bot_customers
                    WHERE business_id = $1 AND customer_id = $2
                    ORDER BY 
                        created_at DESC
                    LIMIT 1
                ''', params=(user_id, customer_id), fetch=True)

                if rows_thread and rows_thread[0].get("thread_id"):
                    thread_id = str(rows_thread[0]["thread_id"])
                    business_name = rows_thread[0].get("business_name") or business_name
                else:
                    thread_id = str(uuid.uuid4())

                for m in messages:
                    msg_obj = {
                        "id": m.get("id"),
                        "from": m.get("from"),
                        "author": m.get("author"),
                        "body": m.get("body"),
                        "timestamp": m.get("timestamp"),
                        "isFromMe": m.get("isFromMe"),
                        "hasMedia": m.get("hasMedia")
                    }

                    # Сохраняем в БД
                    await insert_bot_customer_messages(
                        business_id = user_id,
                        business_name = business_name,
                        agent_id = None,
                        agent_name = None,
                        service = "whatsapp",
                        thread_id = thread_id,
                        customer_id = customer_id,
                        customer_message = msg_obj
                    )
                    processed_messages += 1
            except Exception:
                logging.exception("[receive_history] error on saving message")

        return {"status": "ok", "processed_chats": processed_chats, "processed_messages": processed_messages}


    @auth_router.post("/wa/history/{user_id}")
    async def receive_history(user_id: str, payload: dict):
        """Ожидает: { threadId, customer_id, messages: [...] }
        Аппендит объект { threadId, customer_id, messages, ts } в services.whatsapp.whatsapp_chat_history (jsonb array).
        """
        thread_id = payload.get("threadId")
        customer_id = payload.get("customer_id") or thread_id
        messages = payload.get("messages", []) or []

        entry = {
            "threadId": thread_id,
            "customer_id": customer_id,
            "messages": messages,
            "ts": int(time.time() * 1000)
        }

        try:
            # Конкатенируем в массив: COALESCE(..., '[]') || to_jsonb(entry)
            await db_conn.execute_query("""
                UPDATE services.whatsapp
                    SET whatsapp_chat_history = COALESCE(whatsapp_chat_history, '[]'::jsonb) 
                            || jsonb_build_array($2::jsonb),
                        updated_at = NOW()
                    WHERE business_id = $1;
            """, params=(user_id, json.dumps(entry)), fetch=False)
            return {"status": "ok"}
        except Exception:
            logging.exception("DB error on appending whatsapp_chat_history")
            raise HTTPException(500, detail="Ошибка при сохранении истории чата")
