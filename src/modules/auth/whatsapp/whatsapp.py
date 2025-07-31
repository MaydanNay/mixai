import os
import json
import httpx
import logging
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Response

from src.database.db_connection import db_conn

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

class ScanEvent(BaseModel):
    session: dict
    timestamp: int

class WhatsAppMessage(BaseModel):
    from_: str
    body: str
    timestamp: int
    isGroup: bool

    class Config:
        allow_population_by_field_name = True


def whatsapp_init(auth_router: APIRouter, templates):
    @auth_router.get("/wa/qr/{user_id}", response_class=Response)
    async def qr_code(user_id: str):
        """Проксируем GET /wa/qr/:userId → WhatsApp-сервер
        Возвращаем HTML с QR или делаем редирект, если уже готово.
        """
        target = f"{BASE_URL}/qr/{user_id}"
        logger.info(f"GET /wa/qr/{user_id} — forwarding to {target}")

        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
                resp = await client.get(target)
        except httpx.RequestError as e:
            logger.error("502 Bad Gateway: cannot reach WhatsApp server", exc_info=e)
            raise HTTPException(502, detail=f"Не удалось достучаться до WhatsApp‑сервера: {e}")
        
        # Проксируем 300-399 редиректы:
        if 300 <= resp.status_code < 400:
            location = resp.headers.get('location', f'/wa/qr/{user_id}')
            return Response(status_code=resp.status_code, headers={'Location': location})
        
        # Любые остальные коды ≠200 считаем ошибкой
        if resp.status_code != 200:
            logger.error("Error response from WhatsApp server", extra={"status": resp.status_code})
            raise HTTPException(resp.status_code, detail="Ошибка от WhatsApp‑сервера")
        
        # Успешно вернули HTML с QR
        logger.info("200 OK - returning QR HTML")
        return Response(content=resp.content, media_type="text/html")
    


    @auth_router.get("/wa/status/{user_id}")
    async def status(user_id: str):
        """Проксируем GET /wa/status/:userId → WhatsApp-сервер
        Возвращаем JSON { ready: true|false }
        """
        target = f"{BASE_URL}/status/{user_id}"
        logger.info(f"GET /wa/status/{user_id} - forwarding to {target}")

        try:
            async with httpx.AsyncClient(timeout=3.0, follow_redirects=False) as client:
                resp = await client.get(target)
        except httpx.RequestError as e:
                logger.error("502 Bad Gateway on status", exc_info=e)
                raise HTTPException(502, detail=str(e))
        
        return Response(content=resp.content, status_code=resp.status_code, media_type="application/json")



    @auth_router.get("/wa/success/{user_id}", response_class=Response)
    async def success_page(user_id: str):
        """Проксируем GET /wa/success/:userId → WhatsApp-сервер
        Возвращаем готовую HTML-страницу
        """
        target = f"{BASE_URL}/success/{user_id}"
        logger.info(f"GET /wa/success/{user_id} — forwarding to {target}")

        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
                resp = await client.get(target)
        except httpx.RequestError as e:
            logger.error("502 Bad Gateway: cannot reach WhatsApp server", exc_info=e)
            raise HTTPException(502, detail=str(e))

        return Response(content=resp.content, status_code=resp.status_code, media_type=resp.headers.get("content-type", "text/html"))
    


    @auth_router.post("/wa/scan/{user_id}")
    async def receive_scan(user_id: str, event: ScanEvent):
        try:
            res = await db_conn.execute_query("""
                INSERT INTO bots.whatsapp_scans (session_data, ts)
                VALUES ($1, TO_TIMESTAMP($2 / 1000.0))
                RETURNING id;
            """, params=(json.dumps(event.session), event.timestamp), fetch=True)

            return {"status": "ok", "scan_id": res[0]['id']}
        except Exception as e:
            logger.error("DB error on scan insert", exc_info=e)
            raise HTTPException(500, detail=str(e))
        
    @auth_router.post("/wa/message/{user_id}")
    async def message(user_id: str, msg: WhatsAppMessage):
        await db_conn.execute_query("""
            INSERT INTO bots.whatsapp_messages (user_id, sender, content, ts, is_group)
            VALUES ($1,$2,$3,TO_TIMESTAMP($4),$5)
        """, params=(user_id, msg.from_, msg.body, msg.timestamp, msg.isGroup), fetch=False)

        return {"status":"ok"}