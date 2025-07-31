import json
import os
import httpx
import logging
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Response

from src.database.db_connection import db_conn

os.makedirs('logs', exist_ok=True)

# Настройка логгера
logger = logging.getLogger("wa_proxy")
logger.setLevel(logging.INFO)

# Вывод в консоль
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
logger.addHandler(console_handler)

host = os.getenv("WHA_HOST", "whatsapp")
port = os.getenv("WHA_PORT", "8070")
url = f"http://{host}:{port}/wa/qr"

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
    @auth_router.post("/wa/scan/{user_id}")
    async def scan(user_id: str, evt: ScanEvent):
        await db_conn.execute_query("""
            INSERT INTO bots.whatsapp_scans (user_id, session_data, ts) 
            VALUES ($1,$2,TO_TIMESTAMP($3/1000.))
        """, params=(user_id, json.dumps(evt.session), evt.timestamp), fetch=False)

        return {"status":"ok"}

    @auth_router.get("/wa/status/{user_id}")
    async def status(user_id: str):
        async with httpx.AsyncClient(follow_redirects=False) as client:
            resp = await client.get(f"http://{host}:{port}/wa/status/{user_id}")
        return Response(status_code=resp.status_code, content=resp.content, media_type="application/json")


    @auth_router.get("/wa/qr/{user_id}", response_class=Response)
    async def qr_code():
        logger.info("GET /wa/qr — forwarding to WhatsApp server")
        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
                resp = await client.get(url)
        except httpx.RequestError as e:
            logger.error("502 Bad Gateway: cannot reach WhatsApp server", exc_info=e)
            raise HTTPException(502, detail=f"Не удалось достучаться до WhatsApp‑сервера: {e}")
        
        # Проксируем 3xx-редиректы:
        if 300 <= resp.status_code < 400:
            location = resp.headers.get('location', '/wa/qr')
            return Response(status_code=resp.status_code, headers={'Location': location})
        
        # Ошибки
        if resp.status_code != 200:
            logger.error("Error response from WhatsApp server", extra={"status": resp.status_code})
            raise HTTPException(resp.status_code, detail="Ошибка от WhatsApp‑сервера")
        
        logger.info("200 OK — returning QR HTML")

        return Response(content=resp.content, media_type="text/html")
    
    @auth_router.get("/wa/success/{user_id}", response_class=Response)
    async def success_page():
        logger.info("GET /wa/success — forwarding to WhatsApp server")
        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
                resp = await client.get("http://{host}:{port}/wa/success/{user_id}")
        except httpx.RequestError as e:
            logger.error("502 Bad Gateway: cannot reach WhatsApp server", exc_info=e)
            raise HTTPException(502, detail=str(e))

        return Response(content=resp.content, status_code=resp.status_code, media_type=resp.headers.get("content-type", "text/html"))
    
    @auth_router.post("/wa/scan/{user_id}")
    async def receive_scan(event: ScanEvent):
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