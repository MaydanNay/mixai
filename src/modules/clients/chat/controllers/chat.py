import os
import re
import uuid
import json
import logging
import asyncio
from PIL import Image
from io import BytesIO
from unidecode import unidecode
from fastapi import HTTPException, Response, UploadFile, File
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.auth.waba.waba_send_message import send_whatsapp_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

cipher = Fernet(os.getenv("ENCRYPTION_KEY"))
if not os.getenv("ENCRYPTION_KEY"):
    raise ValueError("ENCRYPTION_KEY не задан в переменных окружения")

# Функция очистки имени файла (адаптация из download_images_crm.py)
def sanitize_filename(filename: str) -> str:
    filename = unidecode(filename)
    filename = re.sub(r'[^\w\.-]', '_', filename)
    return filename[:50]
    
def chat(mixs_router: APIRouter, templates):
    @mixs_router.get("/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        agent_id = current_user.get("agent_id")

        customers = await db_conn.execute_query('''
            SELECT business_id, service, access_token, customer_id, customer_name, customer_avatar, customer_message, assistant_response, business_response, updated_at
            FROM bots.bot_customers
            WHERE business_id = $1
        ''', params=(business_id,), fetch=True)
        # logging.info(f"[chat_get] customers: {customers}")

        ready = []
        for customer in customers:
            cm = json.loads(customer["customer_message"]) if isinstance(customer["customer_message"], str) else customer["customer_message"]
            try:
                cm = json.loads(cm) if isinstance(cm, str) else cm
            except json.JSONDecodeError:
                logging.error(f"Некорректный JSON в customer_message: {cm}")
                cm = {"content": cm}

            # Парсим assistant_response
            ar = customer.get("assistant_response")
            if isinstance(ar, str):
                ar = json.loads(ar)

            # Парсим business_response
            br = customer.get("business_response")
            if isinstance(br, str):
                br = json.loads(br)

            # Определяем последнее сообщение
            if br:
                last_msg = br["content"]
            elif ar:
                last_msg = ar["content"]
            elif cm:
                last_msg = cm["content"]
            else:
                last_msg = "Нет сообщений"
            last_time = customer["updated_at"].isoformat() if isinstance(customer["updated_at"], datetime) else customer["updated_at"]

            ready.append({
                "service": customer["service"],
                "customer_id": str(customer["customer_id"]),
                "customer_name": customer["customer_name"],
                "customer_avatar": customer["customer_avatar"] or "/chat/images/defaultavatar.png",
                "last_message": last_msg,
                "last_time": last_time
            })

        return templates.TemplateResponse("basic/html/chats.html", {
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
        # logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            created_at = row["created_at"].isoformat()
            cm = row["customer_message"]
            if cm:
                cm_dict = json.loads(cm)
                message = {
                    "text_response": cm_dict.get("content", "") if isinstance(cm_dict, dict) else cm,
                    # "image_response": cm_dict.get("attachments", [])[0] if cm_dict.get("attachments") else None
                    "attachments": cm_dict.get("attachments", []) if isinstance(cm_dict, dict) else []
                }
                history.append({"role": "customer", "message": message, "created_at": created_at})

            # Обработка ответа
            br = row["business_response"]
            ar = row["assistant_response"]
            if ar:
                ar_dict = json.loads(ar)
                message = {
                    "text_response": ar_dict.get("content", "") if isinstance(ar_dict, dict) else ar,
                    # "image_response": ar_dict.get("attachments", [])[0] if ar_dict.get("attachments") else None
                    "attachments": ar_dict.get("attachments", []) if isinstance(ar_dict, dict) else []
                }
                history.append({"role": "assistant", "message": message, "created_at": created_at})
            if br:
                br_dict = json.loads(br)
                message = {
                    "text_response": br_dict.get("content", "") if isinstance(br_dict, dict) else br,
                    # "image_response": br_dict.get("attachments", [])[0] if br_dict.get("attachments") else None
                    "attachments": br_dict.get("attachments", []) if isinstance(br_dict, dict) else []
                }
                history.append({"role": "business", "message": message, "created_at": created_at})

        # Получаем manual_response и manual_response_expires_at
        manual_response_row = await db_conn.execute_query('''
            SELECT manual_response, manual_response_expires_at
            FROM bots.bot_customers
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id), fetch=True)
        
        manual_response = manual_response_row[0]["manual_response"] if manual_response_row else False
        expires_at = manual_response_row[0]["manual_response_expires_at"]
        if expires_at:
            expires_at = int(expires_at.replace(tzinfo=timezone.utc).timestamp())
        else:
            expires_at = None

        return {"history": history, "manual_response": manual_response, "expires_at": expires_at}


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
        
        # Обновляем запись в БД
        await db_conn.execute_query('''
            UPDATE bots.bot_customers
            SET manual_response = TRUE, manual_response_expires_at = NOW() + INTERVAL '30 minutes'
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id))
        
        # Получаем обновлённое значение manual_response_expires_at
        manual_response_row = await db_conn.execute_query('''
            SELECT manual_response, manual_response_expires_at
            FROM bots.bot_customers
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id), fetch=True)

        expires_at = manual_response_row[0]["manual_response_expires_at"]
        expires_at_timestamp = int(expires_at.replace(tzinfo=timezone.utc).timestamp())
        
        return {"status": "ok", "expires_at": expires_at_timestamp}  


    @mixs_router.get("/uploads/{filename}")
    async def serve_uploaded_file(filename: str):
        logging.info(f"Запрос на файл: {filename}")
        file_path = os.path.join("uploads", filename)
        if not os.path.exists(file_path):
            logging.error(f"Файл не найден: {file_path}")
            raise HTTPException(status_code=404, detail="File not found")
        
        ext = os.path.splitext(filename)[1].lower()
        content_type = {
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".pdf": "application/pdf",
            ".txt": "text/plain",
            ".doc": "application/msword",
            ".xls": "application/vnd.ms-excel",
            ".ppt": "application/vnd.ms-powerpoint",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        }.get(ext, "application/octet-stream")
        
        with open(file_path, "rb") as f:
            content = f.read()
        
        return Response(content=content, media_type=content_type)

    @mixs_router.post("/api/upload_attachment")
    async def upload_attachment(request: Request, file: UploadFile = File(...)):
        upload_dir = "uploads"
        os.makedirs(upload_dir, exist_ok=True)

        # Проверка размера файла
        max_size = 100 * 1024 * 1024
        content = await file.read()
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail="Файл слишком большой, максимум 100 МБ")
        
        # Генерируем уникальное имя файла
        ext = os.path.splitext(file.filename)[1].lower()
        unique_id = uuid.uuid4().hex
        base_name = sanitize_filename(os.path.splitext(file.filename)[0])

        new_filename = f"{unique_id}_{base_name}{ext}"
        file_path = os.path.join(upload_dir, new_filename)

        # Сохраняем файл
        if file.content_type.startswith("image/"):
            if ext in (".svg", ".svgz"):
                with open(file_path, "wb") as f:
                    f.write(content)
            else:
                try:
                    # Для изображений: конвертируем в JPEG
                    image = Image.open(BytesIO(content))
                    image = image.convert("RGB")
                    new_filename = f"{unique_id}_{base_name}.jpg"
                    file_path = os.path.join(upload_dir, new_filename)
                    image.save(file_path, "JPEG")
                except Exception as e:
                    logging.error(f"Ошибка обработки изображения: {e}")
                    with open(file_path, "wb") as f:
                        f.write(content)
        else:
            # Для видео или других типов: сохраняем как есть
            with open(file_path, "wb") as f:
                f.write(content)

        # Формируем URL
        url = f"{request.base_url}uploads/{new_filename}"

        return {"url": url}


    # @mixs_router.websocket("/ws/business")
    # async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
    #     if current_user is None:
    #         return RedirectResponse(url=f"/business/login", status_code=303)
        
    #     agent_id = current_user["agent_id"]
    #     await manager_chat.connect(websocket, agent_id)
    #     try:
    #         while True:
    #             data = await websocket.receive_json()
    #             customer_id = data.get("customer_id")
    #             message = data.get("message", {})
    #             message_content = message.get("text_response", "")
    #             # attachments = [message.get("image_response")] if message.get("image_response") else []
    #             attachments = message.get("attachments", [])

    #             if customer_id:
    #                 business_response = {
    #                     "role": "business", 
    #                     "content": message_content, 
    #                     "attachments": attachments
    #                 }
    #                 business_response_json = json.dumps(business_response, ensure_ascii=False)
                    
    #                 # Сохраняем сообщения в БД
    #                 await db_conn.execute_query('''
    #                     INSERT INTO bots.bot_customer_messages 
    #                         (agent_id, customer_id, business_response)
    #                     VALUES 
    #                         ($1, $2, $3::jsonb)
    #                 ''', params=(agent_id, customer_id, business_response_json))
                    
    #                 # Получаем данные о сервисе и токене
    #                 rows = await db_conn.execute_query('''
    #                     SELECT service, access_token, phone_id
    #                     FROM bots.bot_customers
    #                     WHERE agent_id = $1 AND customer_id = $2
    #                 ''', params=(agent_id, customer_id), fetch=True)
    #                 if not rows:
    #                     logging.error(f"Клиент с customer_id {customer_id} не найден")
    #                     continue

    #                 service, encrypted_token, phone_number_id = rows[0]
    #                 access_token = cipher.decrypt(encrypted_token.encode()).decode()
                    
    #                 # Определяем сервис и отправляем сообщение
    #                 if service == "instagram":
    #                     try:
    #                         await send_message_user(
    #                             access_token, customer_id, message_content, attachments
    #                         )
    #                     except Exception as e:
    #                         await manager_chat.send_personal_message({"error": str(e)}, agent_id)
    #                         raise
    #                 elif service == "whatsapp_business_account":
    #                     if message_content and attachments:
    #                     #     await send_whatsapp_message(
    #                     #         access_token=access_token,
    #                     #         phone_number_id=phone_number_id,
    #                     #         recipient=customer_id,
    #                     #         image_url=attachments[0],
    #                     #         caption=message_content
    #                     #     )
    #                     # elif message_content:
    #                         # Отправляем только текст
    #                         await send_whatsapp_message(
    #                             access_token=access_token,
    #                             phone_number_id=phone_number_id,
    #                             recipient=customer_id,
    #                             text=message_content
    #                         )
    #                     # Отправляем только изображение
    #                     for attachment in attachments:
    #                         if attachment.lower().endswith(('.jpg', '.jpeg', '.png')):
    #                             await send_whatsapp_message(
    #                                 access_token=access_token,
    #                                 phone_number_id=phone_number_id,
    #                                 recipient=customer_id,
    #                                 image_url=attachment
    #                             )
    #                         elif attachment.lower().endswith(('.mp3', '.ogg')):
    #                             await send_whatsapp_message(
    #                                 access_token=access_token,
    #                                 phone_number_id=phone_number_id,
    #                                 recipient=customer_id,
    #                                 audio_url=attachment
    #                             )
    #                         elif attachment.lower().endswith(('.mp4', '.3gp')):
    #                             await send_whatsapp_message(
    #                                 access_token=access_token,
    #                                 phone_number_id=phone_number_id,
    #                                 recipient=customer_id,
    #                                 video_url=attachment
    #                             )
    #                     else:
    #                         logging.warning(f"Неподдерживаемый тип вложения: {attachment}")
    #                     logging.info("Сообщения отправлены через WhatsApp")

    #                 else:
    #                     logging.error(f"Неподдерживаемый сервис: {service}")

    #                 # Отправляем в чат через WebSocket
    #                 message_data = {
    #                     "type": "sent_message",
    #                     "customer_id": customer_id,
    #                     "message": {
    #                         "text_response": message_content,
    #                         "image_response": attachments[0] if attachments else None
    #                     }
    #                 }
    #                 logging.info(f"Отправка сообщения через WebSocket: {message_data}")
    #                 await manager_chat.send_personal_message(message_data, agent_id)
    #     except WebSocketDisconnect:
    #         manager_chat.disconnect(websocket, agent_id)


    @mixs_router.websocket("/ws/business")
    async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        agent_id = current_user["agent_id"]
        await manager_chat.connect(websocket, agent_id)
        try:
            while True:
                data = await websocket.receive_json()
                customer_id = data.get("customer_id")
                message = data.get("message", {})
                message_content = message.get("text_response", "")
                attachments = message.get("attachments", [])
                
                if customer_id:
                    business_response = {
                        "role": "business",
                        "content": message_content,
                        "attachments": attachments
                    }
                    business_response_json = json.dumps(business_response, ensure_ascii=False)
                    
                    await db_conn.execute_query('''
                        INSERT INTO bots.bot_customer_messages 
                            (agent_id, customer_id, business_response)
                        VALUES 
                            ($1, $2, $3::jsonb)
                    ''', params=(agent_id, customer_id, business_response_json))
                    
                    rows = await db_conn.execute_query('''
                        SELECT service, access_token, phone_id
                        FROM bots.bot_customers
                        WHERE agent_id = $1 AND customer_id = $2
                    ''', params=(agent_id, customer_id), fetch=True)
                    if not rows:
                        logging.error(f"Клиент с customer_id {customer_id} не найден")
                        continue

                    service, encrypted_token, phone_number_id = rows[0]
                    access_token = cipher.decrypt(encrypted_token.encode()).decode()
                    
                    if service == "instagram":
                        try:
                            await send_message_user(
                                access_token, customer_id, message_content, attachments
                            )
                        except Exception as e:
                            await manager_chat.send_personal_message({"error": str(e)}, agent_id)
                            raise
                    elif service == "whatsapp_business_account":
                        if message_content and not attachments:
                            await send_whatsapp_message(
                                access_token=access_token,
                                phone_number_id=phone_number_id,
                                recipient=customer_id,
                                text=message_content
                            )
                        for attachment in attachments:
                            file_ext = os.path.splitext(attachment)[1].lower()
                            filename = os.path.basename(attachment)
                            logging.info(f"Отправляем запрос для документа: {json.dumps(message, ensure_ascii=False)}")
                            if file_ext in ['.jpg', '.jpeg', '.png']:
                                await send_whatsapp_message(
                                    access_token=access_token,
                                    phone_number_id=phone_number_id,
                                    recipient=customer_id,
                                    image_url=attachment,
                                    caption=message_content if message_content else None
                                )
                            elif file_ext in ['.mp4', '.3gp']:
                                await send_whatsapp_message(
                                    access_token=access_token,
                                    phone_number_id=phone_number_id,
                                    recipient=customer_id,
                                    video_url=attachment,
                                    caption=message_content if message_content else None
                                )
                            elif file_ext in ['.mp3', '.ogg', '.aac', '.m4a', '.amr', '.opus']:
                                await send_whatsapp_message(
                                    access_token=access_token,
                                    phone_number_id=phone_number_id,
                                    recipient=customer_id,
                                    audio_url=attachment
                                )
                            elif file_ext in ['.pdf', '.doc', '.docx', '.txt', '.xlsx', '.xls', '.ppt', '.pptx']:
                                await send_whatsapp_message(
                                    access_token=access_token,
                                    phone_number_id=phone_number_id,
                                    recipient=customer_id,
                                    document_url=attachment,
                                    filename=filename
                                )
                            else:
                                logging.warning(f"Неподдерживаемый тип файла: {file_ext}")

                    message_data = {
                        "type": "sent_message",
                        "customer_id": customer_id,
                        "message": {
                            "text_response": message_content,
                            "attachments": attachments
                        }
                    }
                    await manager_chat.send_personal_message(message_data, agent_id)
        except WebSocketDisconnect:
            manager_chat.disconnect(websocket, agent_id)