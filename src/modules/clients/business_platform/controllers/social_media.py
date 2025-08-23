import logging
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Cookie, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.auth.waba.waba_phone import waba_phone_register
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def social_media(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/social-media", response_class=HTMLResponse)
    async def get_social_media(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        instagram_connected = False
        waba_connected = False
    
        # Проверяем наличие Instagram в БД
        instagram_token_result = await db_conn.execute_query("""
            SELECT instagram_access_token 
            FROM services.instagram_business
            WHERE business_id = $1;
        """, (business_id,))
        instagram_connected = True if instagram_token_result else False

        # Проверяем наличие WABA в БД
        waba_token_result = await db_conn.execute_query("""
            SELECT waba_phone_number_id 
            FROM services.waba
            WHERE business_id = $1
        """, (business_id,))
        waba_connected = True if waba_token_result else False

        # Проверяем наличие Whatsapp в БД
        whatsapp_token_result = await db_conn.execute_query("""
            SELECT business_id 
            FROM services.whatsapp
            WHERE business_id = $1
        """, (business_id,))
        whatsapp_connected = True if whatsapp_token_result else False

        return templates.TemplateResponse("social-media.html", {
            "request": request, "user_id": business_id,
            "instagram_connected": instagram_connected, "waba_connected": waba_connected, "whatsapp_connected": whatsapp_connected
        })
    
    
    @business_router.get("/business/instagram", response_class=HTMLResponse)
    async def get_instagram(request: Request, instagram_auth_id: str | None = Cookie(default=None)):
        rows = await db_conn.execute_query("""
            SELECT business_name
            FROM services.instagram_business
            WHERE auth_instagram_id = $1
        """, (instagram_auth_id,))
        if rows:
            first = rows[0]
            business_name = first["business_name"]
        else:
            business_name = "Неизвестно"

        return templates.TemplateResponse("instagram.html", {
            "request": request, "business_name": business_name
        })


    @business_router.get("/business/instagram/logout", response_class=HTMLResponse)
    async def get_instagram(request: Request, current_user: dict = Depends(get_current_entity)):
        template_response = templates.TemplateResponse("social-media.html", {"request": request})
        template_response.delete_cookie(key="instagram_auth_id", path="/")

        return template_response
    

    
    @business_router.get("/business/waba", response_class=HTMLResponse)
    async def get_waba(request: Request, waba_id: str = Cookie(None)):
        error: str | None = None
        waba_phone_number = "Неизвестно"
        waba_access_token = None
        
        try:
            if waba_id is None:
                raise ValueError("Нет идентификатора WABA (cookie ‘waba_id’ не установлен)")
            
            rows = await db_conn.execute_query("""
                SELECT waba_phone_number, waba_access_token
                FROM services.waba
                WHERE waba_id = $1
            """, (int(waba_id),))
            if rows:
                first = rows[0]
                waba_phone_number = first["waba_phone_number"]
                waba_access_token = first["waba_access_token"]
        except Exception as e:
            logging.error(f"Ошибка в get_whatsapp: {e}")
            error = str(e)

        return templates.TemplateResponse("waba.html", {
            "request": request, "waba_phone_number": waba_phone_number, "waba_access_token": waba_access_token, "error": error
        })
    
    @business_router.get("/business/waba/logout", response_class=HTMLResponse)
    async def logout(request: Request, current_user: dict = Depends(get_current_entity)):
        business_id = current_user.get("business_id")
        if not business_id:
            logging.warning("logout called but business_id missing in current_user")
            raise HTTPException(status_code=400, detail="business_id отсутствует")
    
        try:
            await db_conn.execute_query("""
                DELETE FROM services.waba 
                WHERE business_id = $1
            """, (business_id,))
            logging.info(f"WABA data deleted for business_id={business_id}")
        except Exception as e:
            logging.exception(f"Ошибка при удалении данных waba для business_id={business_id}: {e}")
            raise HTTPException(status_code=500, detail="Ошибка при удалении данных")
    
        redirect = RedirectResponse(url="/business/social-media", status_code=302)
        redirect.delete_cookie(key="waba_id", path="/")
        
        return redirect
    
    
    @business_router.get("/business/waba/phone/register", response_class=HTMLResponse)
    async def get_whatsapp_register(request: Request, waba_id: str = Cookie(None)):
        return templates.TemplateResponse("six-digit-code.html", {"request": request, "waba_id": waba_id})
    
    @business_router.post("/business/waba/phone/register", response_class=HTMLResponse)
    async def post_whatsapp_register(waba_id: int | None = Cookie(default=None), code: int = Form(...)):
        # Проверяем наличие WABA в БД
        rows = await db_conn.execute_query("""
            SELECT waba_phone_number_id 
            FROM services.waba
            WHERE waba_id = $1
        """, (waba_id,))
        if rows:
            first = rows[0]
            waba_phone_number_id = first["waba_phone_number_id"]
        else:
            waba_phone_number_id = None

        # Регистрируем номер телефона
        result = await waba_phone_register(waba_phone_number_id, code)
        logging.info(f"register: {result}")

        # Если ошибка - возвращаем HTML с сообщением и 400 статусом
        if result.startswith("Ошибка"):
            content = f"""
                <html>
                    <body>
                        <h1>Ошибка при регистрации номера</h1>
                        <p>{result}</p>
                    </body>
                </html>
            """
            return HTMLResponse(content=content, status_code=400)
        
        return RedirectResponse("/business/waba", status_code=303)
    