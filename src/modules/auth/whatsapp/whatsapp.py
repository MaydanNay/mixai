import asyncio
import os
import logging
import random
import uuid
import requests
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.database.db_queries_history import insert_bot_customer_messages, insert_bot_customers

WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
WHA_PORT = os.getenv("WHA_PORT", "8070")
BASE_URL = f"http://{WHA_HOST}:{WHA_PORT}/wa"

INTERNAL_WA_SECRET = os.getenv("INTERNAL_WA_SECRET")
INTERNAL_WA_URL = os.getenv("INTERNAL_WA_URL", "http://whatsapp:8070/wa/internal/cleanup")

def _http_post(url, json_data, timeout=30, headers=None):
    try:
        return requests.post(url, json=json_data, timeout=timeout, headers=headers or {})
    except Exception as e:
        raise

def _http_get(url, timeout=5):
    try:
        return requests.get(url, timeout=timeout)
    except Exception as e:
        raise


async def send_whatsapp_message(
    user_id: str,
    number: str,
    message: str = None,
    image_url = None,
    media_type: str = None,
    filename: str = None
):
    idempotency_key = uuid.uuid4().hex  
    wa_send_url = f"http://whatsapp:8070/wa/send"
    wa_status_url = f"http://whatsapp:8070/wa/status/{user_id}"
    wa_init_url = f"http://whatsapp:8070/wa/init/{user_id}"

    data = {"userId": user_id, "number": number, "idempotencyKey": idempotency_key}
    if message is not None:
        data["message"] = message
    if image_url:
        data["image_url"] = image_url
    if media_type:
        data["media_type"] = media_type
    if filename:
        data["filename"] = filename

    logging.info("[send_whatsapp_message] preparing send for user=%s to=%s keys=%s", user_id, number, list(data.keys()))

    # 1) быстрый check status
    try:
        st = await asyncio.to_thread(_http_get, wa_status_url, 3)
        if st.status_code == 200:
            payload = {}
            try:
                payload = st.json()
            except Exception:
                payload = {}
            ready = bool(payload.get("ready") or payload.get("authenticated") or payload.get("uiReady"))
            if not ready:
                logging.info("[send_whatsapp_message] wa/status says not ready for %s: %s", user_id, payload)
            else:
                logging.debug("[send_whatsapp_message] wa/status ready for %s", user_id)
        else:
            logging.debug("[send_whatsapp_message] wa/status returned %s for %s", st.status_code, user_id)
    except Exception as e:
        logging.debug("[send_whatsapp_message] wa/status check failed: %s", str(e))

    # 2) Если не готов — инициируем и поллим (бережно)
    try:
        st = await asyncio.to_thread(_http_get, wa_status_url, 2)
        ok = (st.status_code == 200 and (("ready" in (st.text or "")) or ("authenticated" in (st.text or "")) or ("uiReady" in (st.text or ""))))
    except Exception:
        ok = False

    if not ok:
        logging.info("[send_whatsapp_message] trying to init wa client for %s", user_id)
        # fire-and-forget init (node создаст клиента если ещё не создан)
        try:
            await asyncio.to_thread(_http_post, wa_init_url, {}, 5)
        except Exception as e:
            logging.debug("[send_whatsapp_message] wa/init failed (ignored): %s", str(e))

        # poll статус с backoff (макс ~8-10 сек)
        backoff = 0.5
        waited = 0.0
        max_wait = 8.0
        while waited < max_wait:
            try:
                st = await asyncio.to_thread(_http_get, wa_status_url, 3)
                if st.status_code == 200:
                    try:
                        p = st.json()
                        if p.get("ready") or p.get("authenticated") or p.get("uiReady"):
                            logging.info("[send_whatsapp_message] wa became ready for %s after %.2fs", user_id, waited)
                            break
                    except Exception:
                        pass
                # иначе ждать и повторить
            except Exception:
                pass
            sleep_time = backoff + random.random() * 0.2
            await asyncio.sleep(sleep_time)
            waited += sleep_time
            backoff = min(backoff * 1.8, 2.0)

    # 3) теперь пытаемся отправить с retry при 409/5xx
    attempts = 5
    for attempt in range(1, attempts + 1):
        try:
            resp = await asyncio.to_thread(_http_post, wa_send_url, data, 30)
        except Exception as e:
            logging.exception("[send_whatsapp_message] request failed attempt=%s for %s", attempt, user_id)
            if attempt == attempts:
                raise
            await asyncio.sleep(0.5 * attempt)
            continue

        if resp.status_code == 200:
            logging.info("[send_whatsapp_message] ok %s -> 200", wa_send_url)
            try:
                return resp.json()
            except Exception:
                return {"status": "ok", "code": resp.status_code}

        if resp.status_code == 409:
            logging.warning("[send_whatsapp_message] 409 not ready (attempt %s/%s) body=%s", attempt, attempts, resp.text[:300])
            if attempt == attempts:
                resp.raise_for_status()
            await asyncio.sleep(0.6 * attempt)
            continue

        # для прочих ошибок – ретрай на 5xx
        if 500 <= resp.status_code < 600:
            logging.warning("[send_whatsapp_message] server error %s (attempt %s/%s)", resp.status_code, attempt, attempts)
            if attempt == attempts:
                resp.raise_for_status()
            await asyncio.sleep(0.6 * attempt)
            continue

        # прочие 4xx — пробрасываем
        try:
            resp.raise_for_status()
        except Exception:
            logging.error("[send_whatsapp_message] non-2xx final: %s", resp.text[:500])
            raise

    raise RuntimeError("send_whatsapp_message: exhausted retries")

# async def send_whatsapp_message(
#     user_id: str, 
#     number: str, 
#     message: str = None, 
#     image_url = None,
#     media_type: str = None,
#     filename: str = None
# ):
#     url = f"http://whatsapp:8070/wa/send"
#     data = {"userId": user_id, "number": number}
#     if message is not None:
#         data["message"] = message
#     if image_url:
#         data["image_url"] = image_url
#     if media_type:
#         data["media_type"] = media_type
#     if filename:
#         data["filename"] = filename

#     logging.info("[send_whatsapp_message] sending to %s payload keys=%s", url, list(data.keys()))
    
#     try:
#         resp = await asyncio.to_thread(requests.post, url, json=data, timeout=30)
#         try:
#             resp.raise_for_status()
#         except Exception:
#             text = ""
#             try:
#                 text = resp.text
#             except Exception:
#                 text = "<no resp.text>"
#             logging.error("[send_whatsapp_message] node returned non-2xx %s body=%s", resp.status_code, text)
#             raise
#         logging.info("[send_whatsapp_message] ok %s -> %s", url, resp.status_code)
#         try:
#             return resp.json()
#         except Exception:
#             return {"status": "ok", "code": resp.status_code}
#     except requests.exceptions.RequestException as e:
#         logging.exception("[send_whatsapp_message] failed to send to %s", url)
#         raise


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
        business_id = str(current_user.get("business_id"))
        if business_id:
            rows = await db_conn.execute_query("""
                SELECT whatsapp_phone, whatsapp_name, whatsapp_access_token 
                FROM services.whatsapp 
                WHERE business_id = $1
            """, params=(business_id,),)
            if rows:
                phone = rows[0]["whatsapp_phone"]
                name = rows[0]["whatsapp_name"]
                token = rows[0]["whatsapp_access_token"]

        return templates.TemplateResponse("whatsapp.html", {
            "request": request, "error": error, "user_id": business_id, 
            "whatsapp_phone": phone, "whatsapp_name": name, "whatsapp_access_token": token,
        })
    
    
    @auth_router.get("/business/whatsapp/logout")
    async def whatsapp_logout(
        request: Request,
        response: Response,
        current_user: dict = Depends(get_current_entity),
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))

        try:
            # сначала уведомим Node удалить сессию
            headers = {"x-internal-token": INTERNAL_WA_SECRET} if INTERNAL_WA_SECRET else {}
            resp = requests.post(
                INTERNAL_WA_URL, 
                json={
                    "business_id": business_id, 
                    "service": "whatsapp"
                },
                headers=headers, 
                timeout=5
            )
            if resp.status_code >= 400:
                logging.warning("Node cleanup failed: %s %s", resp.status_code, resp.text)
            else:
                logging.info("Node cleanup ok for %s", business_id)
        except Exception as e:
            logging.exception("Node cleanup exception")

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























































    # @auth_router.post("/wa/chats/import/{user_id}")
    # async def import_chats(
    #     request: Request, 
    #     user_id: str, 
    #     current_user: dict = Depends(get_current_entity)
    # ):
    #     if not current_user:
    #         request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
    #         return RedirectResponse(url="/business/login", status_code=303)
        
    #     try:
    #         rows = await db_conn.execute_query("""
    #             SELECT whatsapp_chats, 
    #                 whatsapp_phone, whatsapp_name, whatsapp_access_token
    #             FROM services.whatsapp 
    #             WHERE business_id = $1
    #         """, params=(user_id,))
    #         if rows:
    #             chats = rows[0].get("whatsapp_chats")
    #             business_name_from_db = rows[0].get("whatsapp_name")
    #             stored_phone = rows[0].get("whatsapp_phone")
    #             access_token = rows[0].get("whatsapp_access_token")
    #         else:
    #             chats = []
    #             business_name_from_db = ''
    #             stored_phone = None
    #             access_token = None
    #     except Exception:
    #         logging.exception("Error reading services.whatsapp")
    #         chats = []
    #         business_name_from_db = ''
    #         stored_phone = None
    #         access_token = None

    #     seen_customers = set()       # все customer_id, которые уже обработаны (чаты или сообщения)
    #     created_threads = 0
    #     updated_threads = 0

    #     processed_chats = 0
    #     for raw_ch in chats:
    #         try:
    #             ch = raw_ch
    #             if isinstance(raw_ch, str):
    #                 try:
    #                     ch = json.loads(raw_ch)
    #                 except Exception:
    #                     try:
    #                         import ast
    #                         ch = ast.literal_eval(raw_ch)
    #                     except Exception:
    #                         logging.warning("[import_chats] skipping chat: invalid json string (preview): %s", str(raw_ch)[:200])
    #                         continue

    #             if not isinstance(ch, dict):
    #                 logging.warning("[import_chats] skipping chat: not an object")
    #                 continue

    #             customer_id = ch.get("phone")
    #             if not customer_id:
    #                 logging.warning("[import_chats] skipping chat: missing customer_id")
    #                 continue

    #             customer_name = ch.get("name") or None
    #             last_msg = ch.get("lastMessage") or {}
    #             customer_avatar = None
            
    #             # Ищем уже существующий thread_id
    #             rows_thread = await db_conn.execute_query('''
    #                 SELECT thread_id, business_name
    #                 FROM bots.bot_customers
    #                 WHERE business_id = $1 AND customer_id = $2
    #                 ORDER BY 
    #                     created_at DESC
    #                 LIMIT 1
    #             ''', params=(user_id, customer_id), fetch=True)

    #             if rows_thread and rows_thread[0].get("thread_id"):
    #                 thread_id = str(rows_thread[0]["thread_id"])
    #                 business_name = rows_thread[0].get("business_name") or business_name_from_db
    #             else:
    #                 thread_id = str(uuid.uuid4())
    #                 business_name = business_name_from_db
                
    #             # Сохраняем в БД
    #             await insert_bot_customers(
    #                 business_id = user_id,
    #                 business_name = business_name,
    #                 agent_id = None,
    #                 agent_name = None,
    #                 service = "whatsapp",
    #                 access_token = access_token,
    #                 phone_id = stored_phone,
    #                 thread_id = thread_id,
    #                 customer_id = customer_id,
    #                 customer_name = customer_name,
    #                 customer_message = last_msg,
    #                 customer_avatar = customer_avatar
    #             )
    #             processed_chats += 1
    #         except Exception:
    #             logging.exception("[receive_chats] error on processing chat")
    #             continue

    #     processed_messages = 0
        
    #     # helper: преобразовать ts (datetime | int | str) -> int (unix seconds) или None
    #     def _ts_to_seconds(ts):
    #         if ts is None:
    #             return None
    #         try:
    #             if isinstance(ts, (int, float)):
    #                 t = float(ts)
    #                 if t > 1e11:
    #                     return int(t / 1000.0)
    #                 return int(t)
    #             if isinstance(ts, datetime):
    #                 return int(ts.timestamp())
    #             if isinstance(ts, str):
    #                 t = float(ts)
    #                 if t > 1e11:
    #                     return int(t / 1000.0)
    #                 return int(t)
    #         except Exception:
    #             return None

    #     try:
    #         # Получаем список уникальных customer_id из whatsapp_messages
    #         cust_rows = await db_conn.execute_query("""
    #             SELECT DISTINCT customer_id
    #             FROM services.whatsapp_messages
    #             WHERE business_id = $1
    #         """, params=(user_id,), fetch=True)
    #         customer_ids = [r.get("customer_id") for r in (cust_rows or []) if r.get("customer_id")]
    #     except Exception:
    #         logging.exception("[import_chats] error reading whatsapp_messages customers")
    #         customer_ids = []

    #     for cust in customer_ids:
    #         try:
    #             # Ищем уже существующий thread_id
    #             rows_thread = await db_conn.execute_query('''
    #                 SELECT thread_id, business_name
    #                 FROM bots.bot_customers
    #                 WHERE business_id = $1 AND customer_id = $2
    #                 ORDER BY 
    #                     created_at DESC
    #                 LIMIT 1
    #             ''', params=(user_id, cust), fetch=True)

    #             if rows_thread and rows_thread[0].get("thread_id"):
    #                 thread_id = str(rows_thread[0]["thread_id"])
    #                 business_name = rows_thread[0].get("business_name") or business_name_from_db
    #             else:
    #                 thread_id = str(uuid.uuid4())
    #                 business_name = business_name_from_db

    #                 # Создаём запись в bot_customers чтобы не фрагментировать потоки
    #                 try:
    #                     await insert_bot_customers(
    #                         business_id = user_id,
    #                         business_name = business_name,
    #                         agent_id = None,
    #                         agent_name = None,
    #                         service = "whatsapp",
    #                         access_token = access_token,
    #                         phone_id = stored_phone,
    #                         thread_id = thread_id,
    #                         customer_id = cust,
    #                         customer_name = None,
    #                         customer_message = None,
    #                         customer_avatar = None
    #                     )
    #                     processed_chats += 1
    #                 except Exception:
    #                     logging.exception("[import_chats] insert_bot_customers (from messages) failed")

    #             # Теперь берем все сообщения для этого customer_id
    #             msgs = await db_conn.execute_query("""
    #                 SELECT message_id, sender, author, body, ts, is_from_me, has_media, raw
    #                 FROM services.whatsapp_messages
    #                 WHERE business_id = $1 AND customer_id = $2
    #                 ORDER BY ts ASC NULLS LAST
    #             """, params=(user_id, cust), fetch=True)

    #             if not msgs:
    #                 continue
                
    #             for r in msgs:
    #                 try:
    #                     ts_val = _ts_to_seconds(r.get("ts"))
    #                     msg_obj = {
    #                         "id": r.get("message_id"),
    #                         "from": r.get("sender"),
    #                         "author": r.get("author"),
    #                         "body": r.get("body"),
    #                         "timestamp": ts_val,
    #                         "isFromMe": bool(r.get("is_from_me")),
    #                         "hasMedia": bool(r.get("has_media")),
    #                     }
    #                     # Сохраняем в bot_customer_messages через helper
    #                     try:
    #                         await insert_bot_customer_messages(
    #                             business_id = user_id,
    #                             business_name = business_name,
    #                             agent_id = None,
    #                             agent_name = None,
    #                             service = "whatsapp",
    #                             thread_id = thread_id,
    #                             customer_id = cust,
    #                             customer_message = msg_obj
    #                         )
    #                         processed_messages += 1
    #                     except Exception:
    #                         logging.exception("[import_chats] insert_bot_customer_messages failed")
    #                         continue
    #                 except Exception:
    #                     logging.exception("[import_chats] error on processing single message")
    #                     continue
    #         except Exception:
    #             logging.exception("[import_chats] error on saving message")
    #             continue

    #     return {"status": "ok", "processed_chats": processed_chats, "processed_messages": processed_messages}