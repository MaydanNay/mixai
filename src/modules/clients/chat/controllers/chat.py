import os
import re
import uuid
import json
import logging
import asyncio
from PIL import Image
from io import BytesIO
from unidecode import unidecode
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.responses import RedirectResponse
from fastapi import HTTPException, Response, UploadFile, File
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.auth.waba.waba_send_message import send_whatsapp_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

def normalize_attachments(raw_atts):
    atts = []
    for att in raw_atts or []:
        # 1) старый формат из Instagram / AI API
        if isinstance(att, dict) and "type" in att and isinstance(att.get("payload"), dict) and "url" in att["payload"]:
            atts.append({"type": att["type"], "url": att["payload"]["url"]})
        # 2) новый формат из вашего WebSocket: { type, url }
        elif isinstance(att, dict) and "type" in att and "url" in att:
            atts.append({"type": att["type"], "url": att["url"]})
        # 3) чистый URL-строка
        elif isinstance(att, str):
            ext = att.rsplit(".", 1)[-1].lower()
            mime = "image" if ext in ("jpg","jpeg","png","gif") else "file"
            atts.append({"type": mime, "url": att})
        else:
            logging.warning(f"Unknown attachment format in history: {att!r}")
    return atts


async def insert_bot_customers(
    agent_id: str, customer_id: str, business_response: dict
) -> None:
    try:
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                agent_id, customer_id, business_response)
            VALUES 
                ($1, $2, $3::jsonb)
            ON CONFLICT (agent_id, customer_id) DO UPDATE
            SET business_response = EXCLUDED.business_response,
                updated_at = CURRENT_TIMESTAMP
        ''', params=(agent_id, customer_id, business_response))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)

# Функция очистки имени файла (адаптация из download_images_crm.py)
def sanitize_filename(filename: str) -> str:
    filename = unidecode(filename)
    filename = re.sub(r'[^\w\.-]', '_', filename)
    return filename[:50]
    
def chat(mixs_router: APIRouter, templates):
    @mixs_router.get("/api/chats")
    async def get_chats(current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        agent_id = current_user.get("agent_id")

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        customers = await db_conn.execute_query('''
            SELECT business_id, service, access_token, customer_id, customer_name, customer_avatar, customer_message, assistant_response, business_response, updated_at
            FROM bots.bot_customers
            WHERE business_id = $1
            ORDER BY updated_at DESC
        ''', params=(business_id,), fetch=True)
        logging.info(f"[chat_get] customers: {customers}")

        ready = []
        for customer in customers:
            # customer_message
            cm = customer["customer_message"]
            if isinstance(cm, str):
                try:
                    cm = json.loads(cm)
                except json.JSONDecodeError:
                    cm = {"content": cm}

            # assistant_response
            raw_ar = customer["assistant_response"]
            if raw_ar is None:
                ar = None
            else:
                try:
                    parsed = json.loads(raw_ar) if isinstance(raw_ar, str) else raw_ar
                except json.JSONDecodeError:
                    parsed = raw_ar
                # если это не dict — оборачиваем
                ar = parsed if isinstance(parsed, dict) else {"content": parsed}

            # business_response
            raw_br = customer["business_response"]
            if raw_br is None:
                br = None
            else:
                try:
                    parsed = json.loads(raw_br) if isinstance(raw_br, str) else raw_br
                except json.JSONDecodeError:
                    parsed = raw_br
                br = parsed if isinstance(parsed, dict) else {"content": parsed}

            # выбираем источник
            if br and br.get("content"):
                source = br
                has_reply = True
            elif ar and ar.get("content"):
                source = ar
                has_reply = True
            else:
                source = cm
                has_reply = False

            text = source.get("content", "") or ""
            attachments = source.get("attachments", []) or []

            if attachments:
                ext = attachments[0].split('.')[-1].lower()
                preview = "Изображение" if ext in ("jpg","jpeg","png","gif") else "Файл"
            elif text.strip():
                preview = text
            else:
                preview = "Нет сообщений"

            last_time = customer["updated_at"].isoformat() if isinstance(customer["updated_at"], datetime) else customer["updated_at"]

            ready.append({
                "service": customer["service"],
                "customer_id": str(customer["customer_id"]),
                "customer_name": customer["customer_name"],
                "customer_avatar": customer["customer_avatar"] or "/chat/images/defaultavatar.png",
                "last_message": preview,
                "last_time": last_time,
                "unread": not has_reply
            })

            # # В функции chat_get, перед return
            # try:
            #     json_str = json.dumps(ready, ensure_ascii=False)
            #     logging.info(f"Сериализованный JSON chats: {json_str}")
            # except Exception as e:
            #     logging.error(f"Ошибка сериализации chats: {e}")
            #     ready = []
        
        return ready

    @mixs_router.get("/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        agent_id = current_user.get("agent_id")

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        customers = await db_conn.execute_query('''
            SELECT business_id, service, access_token, customer_id, customer_name, customer_avatar, customer_message, assistant_response, business_response, updated_at
            FROM bots.bot_customers
            WHERE business_id = $1
            ORDER BY updated_at DESC
        ''', params=(business_id,), fetch=True)
        logging.info(f"[chat_get] customers: {customers}")

        ready = []
        for customer in customers:
            # customer_message
            cm = customer["customer_message"]
            if isinstance(cm, str):
                try:
                    cm = json.loads(cm)
                except json.JSONDecodeError:
                    cm = {"content": cm}

            # assistant_response
            raw_ar = customer["assistant_response"]
            if raw_ar is None:
                ar = None
            else:
                try:
                    parsed = json.loads(raw_ar) if isinstance(raw_ar, str) else raw_ar
                except json.JSONDecodeError:
                    parsed = raw_ar
                # если это не dict — оборачиваем
                ar = parsed if isinstance(parsed, dict) else {"content": parsed}

            # business_response
            raw_br = customer["business_response"]
            if raw_br is None:
                br = None
            else:
                try:
                    parsed = json.loads(raw_br) if isinstance(raw_br, str) else raw_br
                except json.JSONDecodeError:
                    parsed = raw_br
                br = parsed if isinstance(parsed, dict) else {"content": parsed}

            # выбираем источник
            if br and br.get("content"):
                source = br
                has_reply = True
            elif ar and ar.get("content"):
                source = ar
                has_reply = True
            else:
                source = cm
                has_reply = False

            text = source.get("content", "") or ""
            attachments = source.get("attachments", []) or []

            if attachments:
                ext = attachments[0].split('.')[-1].lower()
                preview = "Изображение" if ext in ("jpg","jpeg","png","gif") else "Файл"
            elif text.strip():
                preview = text
            else:
                preview = "Нет сообщений"

            last_time = customer["updated_at"].isoformat() if isinstance(customer["updated_at"], datetime) else customer["updated_at"]

            ready.append({
                "service": customer["service"],
                "customer_id": str(customer["customer_id"]),
                "customer_name": customer["customer_name"],
                "customer_avatar": customer["customer_avatar"] or "/chat/images/defaultavatar.png",
                "last_message": preview,
                "last_time": last_time,
                "unread": not has_reply
            })

            # # В функции chat_get, перед return
            # try:
            #     json_str = json.dumps(ready, ensure_ascii=False)
            #     logging.info(f"Сериализованный JSON chats: {json_str}")
            # except Exception as e:
            #     logging.error(f"Ошибка сериализации chats: {e}")
            #     ready = []

        return templates.TemplateResponse("basic/html/chats.html", {
            "request": request, "chats": ready, "agent_id": agent_id, "is_owner": is_owner
        })


    @mixs_router.get("/{service}/{customer_id}/messages")
    async def get_history(service: str, customer_id: str, agent_id: str = Query(...), current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        history = []
        rows = await db_conn.execute_query('''
            SELECT agent_id, customer_id, customer_message, assistant_response, business_response, created_at
            FROM bots.bot_customer_messages
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id), fetch=True)
        if not rows:
            return {"history": [], "manual_response": False, "expires_at": None}
        
        # logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            created_at = row["created_at"].isoformat()

            # Обработка customer_message
            cm = row["customer_message"]
            if cm:
                cm_dict = json.loads(cm)
                # # Извлекаем URL из вложений
                # attachments = [
                #     {"type": att["type"], "url": att["payload"]["url"]}
                #     for att in cm_dict.get("attachments", [])
                #     if isinstance(att, dict) and "type" in att and "payload" in att and "url" in att["payload"]
                # ]
                customer_atts = normalize_attachments(cm_dict.get("attachments"))
                history.append({
                    "role": "customer", 
                    "message": {
                        "text_response": cm_dict.get("content", ""),
                        "attachments": customer_atts
                    }, 
                    "created_at": created_at
                })

            # Обработка ответа ассистента
            ar = row["assistant_response"]
            if ar:
                ar_dict = json.loads(ar)
                assistant_atts = normalize_attachments(ar_dict.get("attachments"))
                history.append({
                    "role": "assistant", 
                    "message": {
                        "text_response": ar_dict.get("content", ""),
                        "attachments": assistant_atts
                    }, 
                    "created_at": created_at
                })
            
            # Обработка ответа бизнеса
            br = row["business_response"]
            if br:
                br_dict = json.loads(br)
                business_atts = normalize_attachments(br_dict.get("attachments"))
                history.append({
                    "role": "business", 
                    "message": {
                        "text_response": br_dict.get("content", ""),
                        "attachments": business_atts
                    }, 
                    "created_at": created_at
                })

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

        logging.info(f"history: {history}\n\n\n")
        logging.info(f"manual_response: {manual_response}, expires_at: {expires_at}")
        return {"history": history, "manual_response": manual_response, "expires_at": expires_at}


    @mixs_router.post("/api/set_manual_response")
    async def set_manual_response(
        request: Request, current_user: dict = Depends(get_current_user_optional)
    ):
        data = await request.json()
        customer_id = data.get("customer_id")
        agent_id = data.get("agent_id")
        manual_response = data.get("manual_response", True)
        expires_at = data.get("expires_at")
        
        if not customer_id or not agent_id:
            return {"status": "error", "message": "Missing customer_id or agent_id"}
        
        if manual_response:
            if expires_at is not None:
                if not isinstance(expires_at, (int, float)):
                    raise HTTPException(status_code=400, detail="expires_at должен быть числом (Unix timestamp)")
                expires_at_dt = datetime.fromtimestamp(expires_at, timezone.utc).replace(tzinfo=None)
            else:
                expires_at_dt = None
        else:
            expires_at_dt = None
        
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                agent_id, customer_id, manual_response, manual_response_expires_at)
            VALUES
                ($1, $2, $3, $4)
            ON CONFLICT (agent_id, customer_id)
            DO UPDATE SET manual_response = $3, manual_response_expires_at = $4
        ''', params=(agent_id, customer_id, manual_response, expires_at_dt))
        
        return {"status": "ok", "expires_at": int(expires_at_dt.timestamp()) if expires_at_dt else None}


    @mixs_router.get("/uploads_files/{filename}")
    async def server_uploaded_file(filename: str):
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
        
        # Добавляем заголовки для публичного доступа
        headers = {
            "Access-Control-Allow-Origin": "*",
            "Content-Disposition": f"attachment; filename={filename}"
        }

        return Response(content=content, media_type=content_type, headers=headers)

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
                    url = f"{request.base_url}{upload_dir}/{new_filename}"
                except Exception as e:
                    logging.error(f"Ошибка обработки изображения: {e}")
                    with open(file_path, "wb") as f:
                        f.write(content)
        else:
            # Для видео или других типов: сохраняем как есть
            with open(file_path, "wb") as f:
                f.write(content)
                url = f"{request.base_url}uploads_files/{new_filename}"
            
        return {"url": url}


    @mixs_router.websocket("/ws/business")
    async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        customer_id = None
        agent_id = current_user["agent_id"]
        await manager_chat.connect(websocket, agent_id)
        try:
            while True:
                data = await websocket.receive_json()
                customer_id = data.get("customer_id")
                message = data.get("message", {})

                if not customer_id or not isinstance(message, dict):
                    await manager_chat.send_personal_message({"error": "Invalid data"}, agent_id)
                    continue

                message_content = message.get("text_response", "")
                raw_atts  = message.get("attachments", [])

                attachments = []
                for att in raw_atts:
                    if isinstance(att, dict) and "type" in att and "url" in att:
                        attachments.append(att)
                    elif isinstance(att, str):
                        ext = os.path.splitext(att)[1].lower()
                        mime = ("image" if ext in (".jpg",".jpeg",".png",".gif")
                            else "video" if ext in (".mp4",".webm")
                            else "audio" if ext in (".mp3",".ogg",".wav",".m4a")
                            else "file")
                        attachments.append({"type": mime, "url": att})
                    else:
                        logging.warning(f"Unknown attachment format: {att!r}")
                
                if not all(isinstance(att, dict) and "type" in att and "url" in att for att in attachments):
                    await manager_chat.send_personal_message({"error": "Некорректный формат вложений"}, agent_id)
                    continue

                business_response = {
                    "role": "business",
                    "content": message_content,
                    "attachments": attachments
                }
                business_response_json = json.dumps(business_response, ensure_ascii=False)
                    
                await insert_bot_customers(agent_id, customer_id, business_response_json)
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
                        if attachments and len(attachments) == 1 and attachments[0]['type'] == 'image':
                            business_image = attachments[0]['url']
                        else:
                            business_image = None
                        await send_message_user(
                            access_token=access_token, user_id=customer_id, assistant_text=message_content, assistant_image=business_image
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
                        url = attachment["url"]
                        file_ext = os.path.splitext(url)[1].lower()
                        filename = os.path.basename(url)
                        logging.info(f"Отправляем запрос для документа: {json.dumps(message, ensure_ascii=False)}")
                        
                        if file_ext in ['.jpg', '.jpeg', '.png']:
                            await send_whatsapp_message(
                                access_token=access_token,
                                phone_number_id=phone_number_id,
                                recipient=customer_id,
                                image_url=url,
                                caption=message_content if message_content else None
                            )
                        elif file_ext in ['.mp4', '.3gp']:
                            await send_whatsapp_message(
                                access_token=access_token,
                                phone_number_id=phone_number_id,
                                recipient=customer_id,
                                video_url=url,
                                caption=message_content if message_content else None
                            )
                        elif file_ext in ['.mp3', '.ogg', '.aac', '.m4a', '.amr', '.opus']:
                            await send_whatsapp_message(
                                access_token=access_token,
                                phone_number_id=phone_number_id,
                                recipient=customer_id,
                                audio_url=url
                            )
                        elif file_ext in ['.pdf', '.doc', '.docx', '.txt', '.xlsx', '.xls', '.ppt', '.pptx']:
                            await send_whatsapp_message(
                                access_token=access_token,
                                phone_number_id=phone_number_id,
                                recipient=customer_id,
                                document_url=url,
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
        except WebSocketDisconnect as e:
            logging.info(f"WebSocketDisconnect: {e}")
        finally:
            manager_chat.disconnect(websocket, agent_id)