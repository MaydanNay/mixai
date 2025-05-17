import logging
from fastapi import APIRouter, Cookie, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.register_whatsapp import register_whatsapp_account

def social_media(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/social-media", response_class=HTMLResponse)
    async def social_media(request: Request):
        # Извлечение значений из cookies
        waba_auth_id = request.cookies.get("auth_whatsapp_id")
        waba_id_int = int(waba_auth_id) if waba_auth_id is not None else None

        logging.info(waba_auth_id)

        instagram_auth_id = request.cookies.get("auth_instagram_id")
        instagram_id_int = int(instagram_auth_id) if instagram_auth_id is not None else None

        # Проверяем наличие Instagram в БД
        query_token = """
            SELECT instagram_access_token 
            FROM services.instagram_business
            WHERE auth_instagram_id = $1;
        """
        # Проверяем наличие WABA в БД
        query_token = """
            SELECT waba_access_token 
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        instagram_token_result = await db_conn.execute_query(query_token, (instagram_id_int,))
        waba_token_result = await db_conn.execute_query(query_token, (waba_id_int,))

        instagram_connected = True if instagram_token_result else False
        waba_connected = True if waba_token_result else False

        return templates.TemplateResponse("/social-media.html", 
            {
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
                "waba_auth_id": waba_auth_id
            }
        )
    
    @business_router.post("/business/waba/phone/register", response_class=HTMLResponse)
    async def post_whatsapp(waba_phone_number_id):
        # Регистрируем номер телефона
        register = register_whatsapp_account(waba_phone_number_id, "362436")
        logging.info(f"register: {register}")
        return {"status": True}