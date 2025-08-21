import os
import json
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

# Настройка логгера
os.makedirs('logs', exist_ok=True)
logger = logging.getLogger("wa_proxy")
logger.setLevel(logging.INFO)

# Вывод в консоль
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
logger.addHandler(console_handler)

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
        logger.warn("avatar download failed", exc_info=e)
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
        business_id = str(current_user["business_id"])

        # Удаляем запись из services.whatsapp
        await db_conn.execute_query("""
            DELETE FROM services.whatsapp WHERE business_id = $1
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
        target = f"{BASE_URL}/qr-status/{user_id}"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(target)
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
        target = f"{BASE_URL}/qr-status/{user_id}"
        qr_data_url = None

        # Попробуем ждать до 15 секунд, опрашивая раз в секунду
        for _ in range(15):
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(target)
            except httpx.RequestError:
                break

            if resp.status_code == 200:
                payload = resp.json()
                qr = payload.get("qr")
                if qr:
                    qr_data_url = qr
                    break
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
        target = f"{BASE_URL}/status/{user_id}"
        try:
            async with httpx.AsyncClient(timeout=3.0, follow_redirects=False) as client:
                resp = await client.get(target)
        except httpx.RequestError as e:
                logger.error("502 Bad Gateway on status", exc_info=e)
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
                    business_id, session_data, session_ts, updated_at)
                VALUES ($1, $2::jsonb, TO_TIMESTAMP($3 / 1000.0), NOW())
                ON CONFLICT (business_id) DO UPDATE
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
                    json.dumps(data.rawInfo) if data.rawInfo else None
                ), fetch=False)
            
            # опционально: скачать аватар и обновить локальный путь
            if data.avatarUrl:
                local = await download_and_store_avatar(data.avatarUrl, user_id)
                if local:
                    await db_conn.execute_query("""
                        UPDATE services.whatsapp
                        SET whatsapp_avatar_local = $2, updated_at = NOW()
                        WHERE business_id = $1;
                    """, params=(user_id, local), fetch=False)

            return {"status": "ok"}
        except Exception as e:
            logging.error("DB error on saving session_data", exc_info=e)
            raise HTTPException(500, detail="Ошибка сохранения данных сессии")

    @auth_router.post("/wa/contacts/{user_id}")
    async def save_contacts(user_id: str, data: dict):
        contacts = data.get("contacts", [])
        contacts_str = json.dumps(contacts)
        # logging.info(f"\n\n\n\n\n===== Контакты от WhatsApp \n\n\n {contacts} \n ===== \n\n\n\n\n")
        try:
            await db_conn.execute_query("""
                UPDATE services.whatsapp
                SET whatsapp_contacts = $2::jsonb, updated_at = NOW()
                WHERE business_id = $1;
            """, params=(user_id, contacts_str), fetch=False)
            return {"status": "ok"}
        except Exception as e:
            logging.error("DB error on saving contacts", exc_info=e)
            raise HTTPException(500, detail="Ошибка при сохранении списка контактов в БД")

    @auth_router.post("/wa/message/{user_id}")
    async def message(user_id: str, msg: WhatsAppMessage):
        """Эндпоинт для получения сообщений от WhatsApp."""
        logging.info(f"\n\n\n\n\n===== Сообщений от WhatsApp \n\n\n {msg} \n ===== \n\n\n\n\n")
        
        # await db_conn.execute_query("""
        #     INSERT INTO services.whatsapp (user_id, sender, content, ts, is_group)
        #     VALUES ($1,$2,$3,TO_TIMESTAMP($4),$5)
        # """, params=(user_id, msg.from_, msg.body, msg.timestamp, msg.isGroup), fetch=False)

        return {"status":"ok"}