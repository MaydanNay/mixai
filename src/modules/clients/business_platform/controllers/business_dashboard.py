import logging
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional
    
def business_dashboard(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/dashboard", response_class=HTMLResponse)
    async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url=f"/business/login", status_code=303)

        # Проверяем, является ли пользователь бизнесом
        role = current_user.get("role")
        if role != "business":
            logging.info("Доступ в личный кабинет бизнеса доступен только business")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Проверяем, есть ли у пользователя business_id
        business_id = current_user.get("business_id")
        if business_id == None:
            logging.info("Произошла ошибка в получении business_id, повторите попытку позже")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Получаем данные профиля, чтобы узнать, установлен ли аватар
        avatar_image = current_user.get("business_profile_avatar_image")
        if avatar_image is None:
            avatar_image = '/common/images/default-avatar.svg'

        # Извлечение значений из cookies
        instagram_access_token = request.cookies.get("access_token_instagram")
        instagram_auth_id = request.cookies.get("auth_instagram_id")
        waba_auth_id = request.cookies.get("auth_whatsapp_id")
        
        # Проверяем наличие Instagram в БД
        query_token = """
            SELECT instagram_access_token 
            FROM services.instagram_business
            WHERE auth_instagram_id = $1
        """
        instagram_token_result = await db_conn.execute_query(query_token, (instagram_auth_id,))
        instagram_connected = True if instagram_token_result else False

        # Проверяем наличие WABA в БД
        query_token = """
            SELECT waba_access_token 
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        waba_token_result = await db_conn.execute_query(query_token, (waba_auth_id,))
        waba_connected = True if waba_token_result else False

        return templates.TemplateResponse("business-dashboard.html", {
            "request": request,
            "user": current_user,
            "avatar_image": avatar_image,
            "instagram_connected": instagram_connected,
            "waba_connected": waba_connected,
        })