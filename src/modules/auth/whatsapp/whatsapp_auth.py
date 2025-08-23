import hashlib
import os
import json
import time
import uuid
import httpx
import asyncio
import logging
import pydantic
from typing import Optional, Dict
from fastapi import BackgroundTasks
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


def whatsapp_auth(auth_router: APIRouter, templates):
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
    

    def gen_fingerprint(sender, body, ts):
        s = f"{sender or ''}|{body or ''}|{str(ts) or ''}"
        return hashlib.sha256(s.encode('utf-8')).hexdigest()

    # @auth_router.post("/wa/message/{user_id}")
    # async def message(user_id: str, msg: dict):
    #     """Обрабатывает live-сообщение от Node.
    #     Ожидает словарь примерно: { id, from, phone, name, body, timestamp, isGroup, isFromMe }
    #     Сохраняет запись в services.whatsapp_messages и пытается найти/создать thread_id через bots.bot_customers.
    #     """
    #     try:
    #         # Приведём поля корректно
    #         msg_id = msg.get("id") or None
    #         sender_raw = msg.get("from") or None
    #         phone = msg.get("phone") or None
    #         name = msg.get("name") or None
    #         body = msg.get("body") or None
    #         ts_raw = msg.get("timestamp")
    #         is_from_me = bool(msg.get("isFromMe"))
    #         has_media = False  # пока нет поля media от Node
    #         raw_json = json.dumps(msg)

    #         # Нормализуем timestamp (ms или s) -> секунды
    #         def _to_seconds(ts):
    #             try:
    #                 t = float(ts)
    #             except Exception:
    #                 return None
    #             if t > 1e11:
    #                 return t / 1000.0
    #             return t
    #         ts_seconds = _to_seconds(ts_raw)

    #         # Найдём существующий thread_id по customer_id (используем phone если есть)
    #         customer_lookup = phone or sender_raw or None
    #         thread_id = None
    #         business_name = None
    #         if customer_lookup:
    #             rows_thread = await db_conn.execute_query('''
    #                 SELECT thread_id, business_name
    #                 FROM bots.bot_customers
    #                 WHERE business_id = $1 AND customer_id = $2
    #                 ORDER BY created_at DESC
    #                 LIMIT 1
    #             ''', params=(user_id, customer_lookup), fetch=True)

    #             if rows_thread and rows_thread[0].get("thread_id"):
    #                 thread_id = str(rows_thread[0]["thread_id"])
    #                 business_name = rows_thread[0].get("business_name")

    #         # Если не нашли — сгенерируем новый thread_id
    #         if not thread_id:
    #             thread_id = str(uuid.uuid4())

    #         # # Вставляем сообщение
    #         # if ts_seconds is not None:
    #         #     await db_conn.execute_query("""
    #         #         INSERT INTO services.whatsapp_messages (
    #         #             business_id, thread_id, customer_id, message_id,
    #         #             sender, author, body, ts, is_from_me, has_media, raw
    #         #         ) VALUES ($1, $2, $3, $4, $5, $6, $7, TO_TIMESTAMP($8), $9, $10, $11::jsonb)
    #         #         ON CONFLICT (business_id, message_id) DO NOTHING;
    #         #     """, params=(user_id, thread_id, customer_lookup, msg_id,
    #         #                   sender_raw, name, body, ts_seconds, is_from_me, has_media, raw_json), fetch=False)
    #         # else:
    #         #     await db_conn.execute_query("""
    #         #         INSERT INTO services.whatsapp_messages (
    #         #             business_id, thread_id, customer_id, message_id,
    #         #             sender, author, body, ts, is_from_me, has_media, raw
    #         #         ) VALUES ($1, $2, $3, $4, $5, $6, $7, NULL, $8, $9, $10::jsonb)
    #         #         ON CONFLICT (business_id, message_id) DO NOTHING;
    #         #     """, params=(user_id, thread_id, customer_lookup, msg_id,
    #         #                   sender_raw, name, body, is_from_me, has_media, raw_json), fetch=False)
    #     except Exception:
    #         logging.exception("save incoming message failed")
    #     return {"status":"ok"}

    

    @auth_router.post("/wa/message/{user_id}")
    async def message(user_id: str, request: Request, background_tasks: BackgroundTasks):
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"status":"error","message":"invalid json"}, status_code=400)

        from src.modules.auth.whatsapp.whatsapp_webhook import process_node_event

        # Запускаем в фоне и отвечаем сразу
        background_tasks.add_task(process_node_event, user_id, payload)
        return {"status":"ok"}


    @auth_router.post("/wa/chats/{user_id}")
    async def receive_chats(user_id: str, payload: dict):
        """Ожидает JSON: { "chats": [ { threadId, isGroup, name, phone, lastMessage, unreadCount }, ... ] }
        Для каждого чата выполняет insert_bot_customers (упрощённо).
        """
        chats = payload.get("chats", []) or []

        # Нормализуем - если элемент строки, попробуем распарсить, иначе сохраним в поле "raw"
        normalized = []
        for c in chats:
            if isinstance(c, str):
                try:
                    c_parsed = json.loads(c)
                    normalized.append(c_parsed)
                    continue
                except Exception:
                    try:
                        import ast
                        c_parsed = ast.literal_eval(c)
                        normalized.append(c_parsed)
                        continue
                    except Exception:
                        logging.warning("[receive_chats] couldn't parse chat string; saving as raw (preview): %s", str(c)[:200])
                        normalized.append({"raw": c})
                        continue
            normalized.append(c)

        try:
            await db_conn.execute_query("""
                UPDATE services.whatsapp
                    SET whatsapp_chats = $2::jsonb, 
                        updated_at = NOW()
                WHERE business_id = $1;
            """, params=(user_id, json.dumps(normalized)), fetch=False)
        except Exception as e:
            logging.error("DB error on saving whatsapp_chats", exc_info=e)
            raise HTTPException(500, detail="Ошибка при сохранении списка чатов в БД")
    
        return {"status": "ok"}

    @auth_router.post("/wa/history/{user_id}")
    async def receive_history(user_id: str, payload: dict):
        """Ожидает: { threadId, customer_id, messages: [...] }
        Сохраняет каждое сообщение в services.whatsapp_messages.
        """
        thread_id = payload.get("threadId")
        customer_id = payload.get("customer_id") or thread_id
        messages = payload.get("messages", []) or []
        if not messages:
            return {"status": "ok", "inserted": 0, "reason": "no messages"}
        
        inserted = 0

        # Вспомогательная функция для приведения timestamp к секундам (для TO_TIMESTAMP)
        def _to_seconds(ts):
            try:
                t = float(ts)
            except Exception:
                return None
            if t > 1e11:
                return t / 1000.0
            return t

        for m in messages:
            try:
                if isinstance(m, str):
                    try:
                        m = json.loads(m)
                    except Exception:
                        logging.warning("[receive_history] skipping message: invalid json string")
                        continue

                if not isinstance(m, dict):
                    logging.warning("[receive_history] skipping message: not an object")
                    continue

                sender = m.get("from") or None
                author = m.get("author") or None
                body = m.get("body") or None
                ts_raw = m.get("timestamp")
                ts_seconds = _to_seconds(ts_raw) if ts_raw is not None else None
                is_from_me = bool(m.get("isFromMe"))
                has_media = bool(m.get("hasMedia"))
                raw_json = json.dumps(m)
                message_id = m.get("id") or gen_fingerprint(sender, body, ts_raw)

                # if ts_seconds is not None:
                #     await db_conn.execute_query("""
                #         INSERT INTO services.whatsapp_messages (
                #             business_id, thread_id, customer_id, message_id,
                #             sender, author, body, ts, is_from_me, has_media, raw
                #         ) VALUES ($1, $2, $3, $4, $5, $6, $7, TO_TIMESTAMP($8), $9, $10, $11::jsonb)
                #         ON CONFLICT (business_id, message_id) DO NOTHING;
                #     """, params=(user_id, thread_id, customer_id, message_id,
                #                 sender, author, body, ts_seconds, is_from_me, has_media, raw_json), fetch=False)
                # else:
                #     await db_conn.execute_query("""
                #         INSERT INTO services.whatsapp_messages (
                #             business_id, thread_id, customer_id, message_id,
                #             sender, author, body, ts, is_from_me, has_media, raw
                #         ) VALUES ($1, $2, $3, $4, $5, $6, $7, NULL, $8, $9, $10::jsonb)
                #         ON CONFLICT (business_id, message_id) DO NOTHING;
                #     """, params=(user_id, thread_id, customer_id, message_id,
                #                 sender, author, body, is_from_me, has_media, raw_json), fetch=False)

                inserted += 1
            except Exception:
                logging.exception("[receive_history] error inserting message")
                continue

        return {"status": "ok", "inserted": inserted}