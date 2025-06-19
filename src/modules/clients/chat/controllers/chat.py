import re
import os
import json
import logging
import asyncio
from datetime import datetime
from cryptography.fernet import Fernet
from fastapi import UploadFile, File, Form
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.clients.chat.controllers.conn_manager import ConnectionManager
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

import uuid
from PIL import Image
from io import BytesIO

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

cipher = Fernet(os.getenv("ENCRYPTION_KEY"))
if not os.getenv("ENCRYPTION_KEY"):
    raise ValueError("ENCRYPTION_KEY не задан в переменных окружения")

# Функция очистки имени файла (адаптация из download_images_crm.py)
def sanitize_filename(filename: str) -> str:
    filename = re.sub(r'[^\w\.-]', '_', filename)  # Заменяем недопустимые символы на "_"
    return filename[:50]  # Ограничиваем длину для удобства
    
def chat(mixs_router: APIRouter, templates):
    manager = ConnectionManager()
    
    @mixs_router.get("/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        agent_id = current_user.get("agent_id")

        logging.info(f"[chat_get] business_id: {business_id}\n\n\n")
        
        customers = await db_conn.execute_query('''
            SELECT business_id, service, access_token, customer_id, customer_name, customer_avatar, customer_message, assistant_response, business_response, updated_at
            FROM bots.bot_customers
            WHERE business_id = $1
        ''', params=(business_id,), fetch=True)

        logging.info(f"[chat_get] customers: {customers}")

        ready = []
        for customer in customers:
            cm = json.loads(customer["customer_message"]) if isinstance(customer["customer_message"], str) else customer["customer_message"]
            try:
                cm = json.loads(cm) if isinstance(cm, str) else cm
            except json.JSONDecodeError:
                logger.error(f"Некорректный JSON в customer_message: {cm}")
                cm = {"content": cm}  # Фallback
            # Парсим assistant_response
            ar = customer.get("assistant_response")
            if isinstance(ar, str):
                ar = json.loads(ar)

            # Парсим business_response
            br = customer.get("business_response")
            if isinstance(br, str):
                br = json.loads(br)

            # Определяем последнее сообщение: сначала проверяем ответы, потом сообщение клиента
            if br:
                last_msg = br["content"]
            elif ar:
                last_msg = ar["content"]
            elif cm:
                last_msg = cm["content"]
            else:
                last_msg = "Нет сообщений"

            # last_msg = cm["content"] if cm else (ar["content"] if ar else "Нет сообщений")
            last_time = customer["updated_at"].isoformat() if isinstance(customer["updated_at"], datetime) else customer["updated_at"]

            ready.append({
                "service": customer["service"],
                "customer_id": str(customer["customer_id"]),
                "customer_name": customer["customer_name"],
                "customer_avatar": customer["customer_avatar"] or "/chat/images/defaultavatar.png",
                "last_message": last_msg,
                "last_time": last_time
            })

        return templates.TemplateResponse("chats.html", {
            "request": request, "chats": ready, "agent_id": agent_id
        })

    @mixs_router.get("/{customer_id}/messages")
    async def get_history(customer_id: str, agent_id: str = Query(...), current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        history = []
        rows = await db_conn.execute_query('''
            SELECT agent_id, customer_id, customer_message, assistant_response, business_response, created_at
            FROM bots.bot_customer_messages
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id), fetch=True)

        logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            created_at = row["created_at"].isoformat()

            # Обработка customer_message
            cm = row["customer_message"]
            if cm:
                if isinstance(cm, dict):
                    content = cm.get("content", "")
                elif isinstance(cm, str):
                    try:
                        cm_dict = json.loads(cm)
                        if isinstance(cm_dict, dict):
                            content = cm_dict.get("content", "")
                        else:
                            content = cm  # Если не словарь, используем строку как есть
                    except json.JSONDecodeError:
                        content = cm  # Если JSON некорректен, используем строку
                else:
                    content = str(cm)
                history.append({
                    "role": "customer",
                    "content": content,
                    "created_at": created_at
                })

            # Обработка assistant_response
            ar = row["assistant_response"]
            if ar:
                if isinstance(ar, dict):
                    content = ar.get("content", "")
                elif isinstance(ar, str):
                    try:
                        ar_dict = json.loads(ar)
                        if isinstance(ar_dict, dict):
                            content = ar_dict.get("content", "")
                        else:
                            content = ar
                    except json.JSONDecodeError:
                        content = ar
                else:
                    content = str(ar)
                history.append({
                    "role": "assistant",
                    "content": content,
                    "created_at": created_at
                })

            # Обработка business_response
            br = row["business_response"]
            if br:
                if isinstance(br, dict):
                    content = br.get("content", "")
                elif isinstance(br, str):
                    try:
                        br_dict = json.loads(br)
                        if isinstance(br_dict, dict):
                            content = br_dict.get("content", "")
                        else:
                            content = br
                    except json.JSONDecodeError:
                        content = br
                else:
                    content = str(br)
                history.append({
                    "role": "business",
                    "content": content,
                    "created_at": created_at
                })

        return {"history": history}



    @mixs_router.post("/api/set_manual_response")
    async def set_manual_response(
        request: Request,
        current_user: dict = Depends(get_current_user_optional)
    ):
        data = await request.json()
        customer_id = data.get("customer_id")
        agent_id = data.get("agent_id")
        
        if not customer_id or not agent_id:
            return {"status": "error", "message": "Missing customer_id or agent_id"}
        
        await db_conn.execute_query('''
            UPDATE bots.bot_customers
            SET manual_response = TRUE, manual_response_expires_at = NOW() + INTERVAL '30 minutes'
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id))
        
        return {"status": "ok"}
    

    @mixs_router.post("/api/upload_attachment")
    async def upload_attachment(request: Request, file: UploadFile = File(...)):
        upload_dir = "uploads"
        os.makedirs(upload_dir, exist_ok=True)

        # Генерируем уникальное имя файла
        ext = os.path.splitext(file.filename)[1].lower()  # Получаем расширение
        unique_id = uuid.uuid4().hex  # Уникальный идентификатор
        sanitized_name = sanitize_filename(os.path.splitext(file.filename)[0])
        new_filename = f"{unique_id}_{sanitized_name}{ext}"
        file_path = os.path.join(upload_dir, new_filename)

        # Сохраняем файл
        content = await file.read()
        if file.content_type.startswith("image"):
            # Для изображений: конвертируем в JPEG (опционально)
            try:
                image = Image.open(BytesIO(content))
                image = image.convert("RGB")
                file_path = os.path.join(upload_dir, f"{unique_id}_{sanitized_name}.jpg")
                image.save(file_path, "JPEG")
                new_filename = f"{unique_id}_{sanitized_name}.jpg"
            except Exception as e:
                logging.error(f"Ошибка обработки изображения: {e}")
                # Если обработка не удалась, сохраняем оригинал
                with open(file_path, "wb") as f:
                    f.write(content)
        else:
            # Для видео или других типов: сохраняем как есть
            with open(file_path, "wb") as f:
                f.write(content)

        # Формируем URL
        url = f"{request.base_url}{upload_dir}/{new_filename}"
        return {"url": url}


    @mixs_router.websocket("/ws/business")
    async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
        agent_id = current_user["agent_id"]
        await manager.connect(websocket, agent_id)
        try:
            while True:
                data = await websocket.receive_json()
                message_type = data.get("type")
                customer_id = data.get("customer_id")
                message_content = data.get("message")
                attachments = data.get("attachments", [])

                if message_type == "new_message" and isinstance(message_content, dict) and message_content.get("role") == "customer":
                    # Симуляция сообщения от клиента
                    message_data = {
                        "type": "new_message",
                        "customer_id": customer_id,
                        "message": message_content
                    }
                    await manager.send_personal_message(json.dumps(message_data), agent_id)
                else:
                    # # Сообщение от бизнеса
                    # business_response = {
                    #     "role": "business",
                    #     "content": message_content if isinstance(message_content, str) else message_content.get("content", ""),
                    #     "attachments": data.get("attachments", [])
                    # }

                            
            
            
                # if customer_id:
                    business_response = {
                        "role": "business", 
                        "content": message_content, 
                        "attachments": attachments
                    }
                    business_response_json = json.dumps(business_response, ensure_ascii=False)
                    
                    # Сохраняем сообщения в БД
                    await db_conn.execute_query('''
                        INSERT INTO bots.bot_customer_messages 
                            (agent_id, customer_id, business_response)
                        VALUES 
                            ($1, $2, $3::jsonb)
                    ''', params=(agent_id, customer_id, business_response_json))
                    
                    # Получаем данные о сервисе и токене
                    rows = await db_conn.execute_query('''
                        SELECT service, access_token
                        FROM bots.bot_customers
                        WHERE agent_id = $1 AND customer_id = $2
                    ''', params=(agent_id, customer_id), fetch=True)
                    if not rows:
                        logging.error(f"Клиент с customer_id {customer_id} не найден")
                        continue

                    service, encrypted_token = rows[0]
                    access_token = cipher.decrypt(encrypted_token.encode()).decode()
                    
                    # Определяем сервис и отправляем сообщение
                    if service == "instagram":
                        try:
                            await send_message_user(access_token, customer_id, message_content, attachments)
                        except Exception as e:
                            await manager.send_personal_message(json.dumps({"error": str(e)}), agent_id)
                            raise
                    elif service == "whatsapp_business_account":
                        # await send_whatsapp_message(access_token, customer_id, message_text, attachments)
                        logging.info("Сообщение из wa")
                    else:
                        logging.error(f"Неподдерживаемый сервис: {service}")

                    # Уведомляем бизнес через WebSocket об отправленном сообщении
                    message_data = {
                        "type": "sent_message",
                        "customer_id": customer_id,
                        "message": business_response
                    }
                    await manager.send_personal_message(json.dumps(message_data), agent_id)
        except WebSocketDisconnect:
            manager.disconnect(websocket, agent_id)














    # @mixs_router.post("/api/send_instagram")
    # async def send_instagram_msg(
    #     customer_id: str = Form(...),
    #     message_text: str = Form(""),
    #     files: list[UploadFile] = File(None),
    #     current_user: dict = Depends(get_current_user_optional)
    # ):
    #     business_id = str(current_user.get("business_id"))
    #     agent_id = current_user["agent_id"]

    #     # Сохраняем сообщение в БД
    #     business_response = {"role": "assistant", "content": message_text}
    #     business_response_json: str = json.dumps(business_response, ensure_ascii=False)

    #     await db_conn.execute_query('''
    #         INSERT INTO bots.bot_customer_messages 
    #             (agent_id, customer_id, business_response)
    #         VALUES 
    #             ($1, $2, $3::jsonb);
    #     ''', params=(agent_id, customer_id, business_response_json))
        
    #     # await db_conn.execute_query('''
    #     #     INSERT INTO bots.bot_customers(
    #     #         business_id, agent_id, customer_id, business_response)
    #     #     VALUES 
    #     #         ($1, $2, $3, $4::jsonb)
    #     #     ON CONFLICT (agent_id, customer_id) DO NOTHING;
    #     # ''', params=(business_id, agent_id, customer_id, business_response_json))

    #     await db_conn.execute_query('''
    #         UPDATE bots.bot_customers
    #         SET business_response = $1::jsonb
    #         WHERE agent_id = $2 AND customer_id = $3
    #     ''', params=(business_response_json, agent_id, customer_id))

    #     # Отправка клиенту
    #     rows = await db_conn.execute_query('''
    #         SELECT service, access_token
    #         FROM bots.bot_customers
    #         WHERE agent_id = $1 AND customer_id = $2
    #     ''', params=(agent_id, customer_id,), fetch=True)

    #     service, encrypted_token = rows[0]
    #     instagram_token = cipher.decrypt(encrypted_token.encode()).decode()

    #     await send_message_user(instagram_token, customer_id, message_text)

    #     # Уведомление бизнеса через WebSocket
    #     message_data = {
    #         "type": "sent_message",
    #         "customer_id": customer_id,
    #         "message": business_response
    #     }
    #     await manager.send_personal_message(json.dumps(message_data), agent_id)

    #     return {"status": "ok"}