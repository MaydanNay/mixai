import json
import os
import uuid
import logging
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.database.db_queries_history import insert_bot_customer_messages, insert_bot_customers

WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
WHA_PORT = os.getenv("WHA_PORT", "8070")
BASE_URL = f"http://{WHA_HOST}:{WHA_PORT}/wa"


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
        for raw_ch in chats:
            try:
                # Если элемент пришёл как строка - пробуем распарсить
                ch = raw_ch
                if isinstance(raw_ch, str):
                    try:
                        ch = json.loads(raw_ch)
                    except Exception:
                        logging.warning("[import_chats] skipping chat: invalid json string")
                        continue

                if not isinstance(ch, dict):
                    logging.warning("[import_chats] skipping chat: not an object")
                    continue

                customer_id = ch.get("phone")
                if not customer_id:
                    logging.warning("[import_chats] skipping chat: missing customer_id")
                    continue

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
                    business_name = business_name
                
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
        for raw_h in histories:
            try:
                # Если элемент пришёл как строка - пробуем распарсить
                h = raw_h
                if isinstance(raw_h, str):
                    try:
                        h = json.loads(raw_h)
                    except Exception:
                        logging.warning("[import_chats] skipping history block: invalid json string")
                        continue

                if not isinstance(h, dict):
                    logging.warning("[import_chats] skipping history block: not an object")
                    continue

                customer_id = h.get("customer_id")
                if not customer_id:
                    logging.warning("[import_chats] skipping history block: missing customer_id/threadId")
                    continue

                messages = h.get("messages") or []
                if not isinstance(messages, list):
                    logging.warning("[import_chats] skipping history block: messages not a list")
                    continue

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
                    business_name = rows_thread[0].get("business_name")
                else:
                    thread_id = str(uuid.uuid4())
                    business_name = business_name

                for m in messages:
                    mm = m
                    if isinstance(m, str):
                        try:
                            mm = json.loads(m)
                        except Exception:
                            logging.warning("[import_chats] skipping message: invalid json string")
                            continue

                    if not isinstance(mm, dict):
                        logging.warning("[import_chats] skipping message: not an object")
                        continue
                
                    msg_obj = {
                        "id": mm.get("id"),
                        "from": mm.get("from"),
                        "author": mm.get("author"),
                        "body": mm.get("body"),
                        "timestamp": mm.get("timestamp"),
                        "isFromMe": mm.get("isFromMe"),
                        "hasMedia": mm.get("hasMedia")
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
                continue

        return {"status": "ok", "processed_chats": processed_chats, "processed_messages": processed_messages}