import os
import json
import time
import uuid
import httpx
import asyncio
import logging
import hashlib
import pydantic
from typing import Optional, Dict
from fastapi import BackgroundTasks, File, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.database.db_queries_history import insert_bot_customer_messages, insert_bot_customers

WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
WHA_PORT = os.getenv("WHA_PORT", "8070")
WHA_BASE_URL = f"http://{WHA_HOST}:{WHA_PORT}/wa"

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
        logging.warning("avatar download failed")
        return None

INTERNAL_WA_SECRET = os.getenv("INTERNAL_WA_SECRET", "maydan2000223")

def _check_internal_token(request: Request):
    token = request.headers.get("x-internal-token") or request.headers.get("X-Internal-Token")
    if token != INTERNAL_WA_SECRET:
        raise HTTPException(status_code=401, detail="unauthorized")

def whatsapp_auth(auth_router: APIRouter, templates):
    @auth_router.head("/wa_sessions/sessions/{session_id}")
    async def session_exists(request: Request, session_id: str):
        row = await db_conn.execute_query("""
            SELECT 1 FROM services.whatsapp
            WHERE session_name = $1 
                AND (session_zip IS NOT NULL OR session_data IS NOT NULL)
            LIMIT 1
        """, params=(session_id,), fetch=True)
        return Response(status_code=200 if row else 404)


    @auth_router.post("/wa_sessions/sessions/{session_id}")
    async def save_session(
        request: Request, 
        session_id: str, 
        file: UploadFile = File(None)
    ):
        # 1) сначала проверим: это внутренний вызов с x-internal-token?
        internal_call = False
        try:
            _check_internal_token(request)
            internal_call = True
        except HTTPException:
            internal_call = False

        # 2) получим business_id из заголовка (если есть)
        header_business_id = request.headers.get("x-business-id")

        # 3) распарсим business_id из session_id, если session_id в формате RemoteAuth-<id>
        parsed_business_id = None
        if session_id and session_id.startswith("RemoteAuth-"):
            parsed_business_id = session_id.replace("RemoteAuth-", "", 1)

       # 4) если это не внутренний вызов, требуем авторизованного пользователя (web UI)
        current_user = None
        try:
            current_user = await get_current_entity(request)
        except Exception:
            current_user = None

        # 5) если current_user отсутствует и это не internal_call — редирект на логин
        if not internal_call and not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # 5) определяем окончательный business_id:
        #    - если internal_call и header_business_id задан — используем header (trusted)
        #    - если not internal_call — используем business_id из current_user (если есть)
        business_id = None
        if current_user:
            business_id = str(current_user.get("business_id")) if current_user.get("business_id") else None
            # если пришёл header — проверяем, что он совпадает с current_user (защита)
            if header_business_id and header_business_id != business_id:
                raise HTTPException(status_code=400, detail="business_id mismatch between header and authenticated user")
        else:
            # current_user нет
            if header_business_id and internal_call:
                business_id = str(header_business_id)
            else:
                business_id = parsed_business_id

        if not business_id:
            raise HTTPException(status_code=400, detail="missing business_id (pass x-business-id header or use session_id RemoteAuth-<id>)")

        # логируем для диагностики
        logging.getLogger("uvicorn.error").info(f"save_session: session_id={session_id} business_id={business_id} internal_call={internal_call} has_current_user={bool(current_user)}")


        content_type = request.headers.get("content-type", "")
        if file is not None:
            data = await file.read()
            await db_conn.execute_query("""
                INSERT INTO services.whatsapp (
                    business_id, session_name, session_zip, session_zip_ts, updated_at
                ) VALUES ($1, $2, $3::bytea, NOW(), NOW())
                ON CONFLICT (business_id)
                DO UPDATE 
                    SET session_name = EXCLUDED.session_name,
                        session_zip = EXCLUDED.session_zip, 
                        session_zip_ts = NOW(), 
                        updated_at = NOW();
            """, params=(business_id, session_id, data), fetch=False)
            return {"status": "ok", "stored": "zip"}
        else:
            try:
                payload = await request.json()
            except Exception:
                raise HTTPException(400, detail="invalid json")
            session_obj = payload.get("session")
            if session_obj is None:
                raise HTTPException(400, detail="missing session")
            await db_conn.execute_query("""
                INSERT INTO services.whatsapp (
                    business_id, session_name, session_data, session_ts, updated_at
                ) VALUES ($1, $2, $3::jsonb, NOW(), NOW())
                ON CONFLICT (business_id)
                DO UPDATE 
                    SET session_name = EXCLUDED.session_name,
                        session_data = EXCLUDED.session_data, 
                        session_ts = NOW(), 
                        updated_at = NOW();
            """, params=(business_id, session_id, json.dumps(session_obj)), fetch=False)
            return {"status": "ok", "stored": "json"}


    @auth_router.get("/wa_sessions/sessions/{session_id}")
    async def get_session(request: Request, session_id: str, download: bool = False):
        row = await db_conn.execute_query("""
            SELECT session_zip, session_zip_ts, session_data
            FROM services.whatsapp
            WHERE session_name = $1
        """, params=(session_id,), fetch=True)
        if not row:
            raise HTTPException(status_code=404)
        
        r = row[0]
        if download and r.get("session_zip") is not None:
            data = r["session_zip"]
            return Response(content=data, media_type="application/zip")
        if r.get("session_data") is not None:
            return {"session": r["session_data"], "session_ts": r.get("session_zip_ts") or None}

        return {"session_exists": True, "session_ts": r.get("session_zip_ts")}


    @auth_router.delete("/wa_sessions/sessions/{session_id}")
    async def delete_session(request: Request, session_id: str):
        _check_internal_token(request)
        await db_conn.execute_query("""
            UPDATE services.whatsapp
                SET session_zip = NULL, 
                    session_data = NULL, 
                    updated_at = NOW()
            WHERE session_name = $1
        """, params=(session_id,), fetch=False)
        return {"status": "ok"}





    # @auth_router.get("/wa/qr-status/{user_id}")
    # async def qr_code(request: Request, user_id: str):
    #     """Проксируем GET /wa/qr-status/:userId → WhatsApp-сервер
    #     Возвращаем HTML с QR или делаем редирект, если уже готово.
    #     """
    #     try:
    #         async with httpx.AsyncClient(timeout=5.0) as client:
    #             resp = await client.get(f"{WHA_BASE_URL}/qr-status/{user_id}")
    #     except httpx.RequestError as e:
    #         logging.error("qr-status: failed to reach WA server", exc_info=e)
    #         raise HTTPException(502, detail=f"Не удалось достучаться до WhatsApp‑сервера: {e}")
        
    #     # Всегда ожидаем JSON от Node.js
    #     if resp.status_code == 200:
    #         payload = resp.json()
    #         return payload 

    #     if resp.status_code == 204:
    #         # return JSONResponse(status_code=204, content=None)
    #         return Response(status_code=204)
        
    #     raise HTTPException(resp.status_code, detail="Ошибка от WhatsApp-сервера")



    @auth_router.get("/wa/qr-status/{user_id}")
    async def qr_code(request: Request, user_id: str):
        """Проксируем GET /wa/qr-status/:userId → WhatsApp-сервер.
        Возвращаем корректный ответ (JSON или 204) и не даём upstream сломать фронт.
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{WHA_BASE_URL}/qr-status/{user_id}")
        except httpx.RequestError as e:
            logging.error("qr-status: failed to reach WA server", exc_info=e)
            raise HTTPException(502, detail=f"Не удалось достучаться до WhatsApp-сервера: {e}")

        # Если upstream вернул явный NO CONTENT — пробрасываем 204
        if resp.status_code == 204:
            return Response(status_code=204)

        # Читаем тело (байты) и контент-тайп
        body_bytes = resp.content or b""
        content_type = resp.headers.get("content-type", "")

        # Если 200 — пытаемся вернуть JSON (благо он ожидается), но делаем это безопасно
        if resp.status_code == 200:
            if not body_bytes or not body_bytes.strip():
                logging.debug("[qr-status] upstream returned empty 200 body, treating as 204 for user=%s", user_id)
                return Response(status_code=204)

            # если JSON - парсим
            looks_like_json = ("application/json" in content_type) or body_bytes.lstrip().startswith(b"{") or body_bytes.lstrip().startswith(b"[")
            if looks_like_json:
                try:
                    payload = resp.json()
                    return JSONResponse(status_code=200, content=payload)
                except Exception as e:
                    logging.warning("[qr-status] invalid JSON from upstream for user=%s; returning text (len=%d). Err: %s",
                        user_id, len(body_bytes), str(e))
                    return Response(status_code=502, content=body_bytes, media_type=content_type or "text/plain")

            return Response(status_code=200, content=body_bytes, media_type=content_type or "text/plain")

        # Остальные коды - пробрасываем код и тело
        logging.warning("[qr-status] upstream returned status=%d for user=%s", resp.status_code, user_id)
        return Response(status_code=resp.status_code, content=body_bytes, media_type=content_type or "text/plain")


    @auth_router.get("/wa/connect/{user_id}", response_class=HTMLResponse)
    async def wa_connect(request: Request, user_id: str):
        """Ждём, пока Node.js сгенерирует QR,
        затем сразу рендерим страницу с готовым qr_data_url.
        """
        qr_data_url = ""
        for _ in range(15):
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(f"{WHA_BASE_URL}/qr-status/{user_id}")
            except httpx.RequestError:
                qr_data_url = ""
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
            elif resp.status_code == 204:
                qr_data_url = ""
            else:
                logging.warning("wa/qr-status returned %s %s", resp.status_code, resp.text)
                qr_data_url = ""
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
                resp = await client.get(f"{WHA_BASE_URL}/status/{user_id}")
        except httpx.RequestError as e:
                logging.error("502 Bad Gateway on status", exc_info=e)
                raise HTTPException(502, detail=str(e))
        
        # Если upstream вернул JSON - парсим и возвращаем корректно
        try:
            payload = resp.json()
            return JSONResponse(status_code=resp.status_code, content=payload)
        except Exception:
            return Response(content=resp.text, status_code=resp.status_code, media_type=resp.headers.get("content-type","text/plain"))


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
    async def save_profile(user_id: str, data: WAProfile):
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