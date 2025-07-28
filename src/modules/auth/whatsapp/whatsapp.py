import os
import httpx

from fastapi import APIRouter, HTTPException, Response

def whatsapp_init(auth_router: APIRouter, templates):
    @auth_router.get("/wa/qr", response_class=Response)
    async def qr_code():
        """Делегируем запрос вашему Node.js‑серверу по локальному адресу
        и возвращаем пользователю HTML с QR‑кодом.
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get("http://127.0.0.1:3000/wa/qr")
        except httpx.RequestError as e:
            raise HTTPException(502, detail=f"Не удалось достучаться до WhatsApp‑сервера: {e}")
        if resp.status_code != 200:
            raise HTTPException(resp.status_code, detail="Ошибка от WhatsApp‑сервера")
        return Response(content=resp.content, media_type="text/html")