import logging
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Cookie, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.register_whatsapp import register_whatsapp_account

def social_media(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/social-media", response_class=HTMLResponse)
    async def social_media(
            request: Request, 
            waba_id: int | None = Cookie(default=None),
            instagram_auth_id: str | None = Cookie(default=None)
        ):
        logging.info(waba_id)

        # Проверяем наличие Instagram в БД
        query_inst = """
            SELECT instagram_access_token 
            FROM services.instagram_business
            WHERE auth_instagram_id = $1;
        """
        instagram_token_result = await db_conn.execute_query(query_inst, (instagram_auth_id,))

        # Проверяем наличие WABA в БД
        query_waba = """
            SELECT waba_phone_number_id 
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        waba_token_result = await db_conn.execute_query(query_waba, (waba_id,))

        instagram_connected = True if instagram_token_result else False
        waba_connected = True if waba_token_result else False

        return templates.TemplateResponse("social-media.html", {
                "request": request, 
                "instagram_connected": instagram_connected,
                "waba_connected": waba_connected
            }
        )
    
    @business_router.get("/business/instagram", response_class=HTMLResponse)
    async def get_instagram(request: Request):
        return templates.TemplateResponse("/instagram.html", {"request": request})
    
    @business_router.get("/business/whatsapp", response_class=HTMLResponse)
    async def get_whatsapp(request: Request, waba_auth_id: str = Cookie(None)):
        return templates.TemplateResponse(
            "whatsapp.html", {
                "request": request,
                "waba_auth_id": waba_auth_id})
    

    @business_router.post("/business/waba/phone/register", response_class=HTMLResponse)
    async def post_whatsapp(
        waba_id: int | None = Cookie(default=None),
        code: int = Form(...)
    ):
        # 1. Проверяем, что waba_id пришёл
        if waba_id is None:
            raise HTTPException(status_code=400, detail="waba_id cookie is missing")

        # 2. Получаем из БД список записей
        query_waba = """
            SELECT waba_phone_number_id 
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query_waba, (waba_id,))

        # 3. Проверяем, что запись есть
        if not rows:
            raise HTTPException(status_code=404, detail="WhatsApp business account not found")

        # 4. Достаём из первой строки первый столбец
        #    — если execute_query выдаёт list[tuple], то rows[0][0]
        #    — если list[Record], то rows[0].waba_phone_number_id
        first = rows[0]
        if isinstance(first, tuple) or isinstance(first, list):
            raw_id = first[0]
        else:
            raw_id = getattr(first, "waba_phone_number_id", None)

        if raw_id is None:
            raise HTTPException(status_code=500, detail="Cannot extract phone number ID")

        # 5. Конвертируем в int
        try:
            waba_phone_number_id = int(raw_id)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=500,
                detail=f"Invalid phone number ID type: {type(raw_id).__name__}"
            )

        # 6. Регистрируем номер
        register = register_whatsapp_account(waba_phone_number_id, code)
        logging.info(f"register: {register}")

        # 7. Редиректим на страницу WhatsApp
        return RedirectResponse("/business/whatsapp", status_code=303)
