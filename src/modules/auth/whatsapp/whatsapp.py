import os
import httpx
import logging

from fastapi import APIRouter, HTTPException, Response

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

def whatsapp_init(auth_router: APIRouter, templates):
    @auth_router.get("/wa/qr", response_class=Response)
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
    
    @auth_router.get("/wa/success", response_class=Response)
    async def success_page():
        logger.info("GET /wa/success — forwarding to WhatsApp server")
        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
                # пробрасываем запрос прямо в Express
                resp = await client.get(f"http://{host}:{port}/wa/success")
        except httpx.RequestError as e:
            logger.error("502 Bad Gateway: cannot reach WhatsApp server", exc_info=e)
            raise HTTPException(502, detail=str(e))

        # возвращаем то же тело и заголовки от Express
        return Response(content=resp.content, 
                        status_code=resp.status_code,
                        media_type=resp.headers.get("content-type", "text/html"))