import logging
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.utils.token_security import get_current_user_optional

def business_dashboard(business_router: APIRouter, templates):
    @business_router.get("/business/dashboard", response_class=HTMLResponse)
    async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            request.session["error"] = "Произошла ошибка, current_user пустой, повторите попытку позже"
            return RedirectResponse(url=f"/business/login", status_code=303)

        user_id = str(current_user["user_id"])
        if user_id == None:
            logging.info("Произошла ошибка в получении user_id, повторите попытку позже")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        role = current_user.get("role")
        if role != "business":
            logging.info("Доступ в личный кабинет бизнеса доступен только business")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Извлечение значений из cookies
        access_token_instagram = request.cookies.get("access_token_instagram")
        auth_instagram_id = request.cookies.get("auth_instagram_id")
        logging.info(f"Cookie - access_token: {access_token_instagram}, auth_instagram_id: {auth_instagram_id}")
        
        # Получаем данные профиля, чтобы узнать, установлен ли аватар
        query_avatar = """
            SELECT avatar_image_path 
            FROM managers_and_businesses.businesses
            WHERE user_id = $1
        """
        result_avatar = await db_conn.execute_query(query_avatar, (user_id,))
        avatar_image_path = result_avatar[0]["avatar_image_path"] if result_avatar and result_avatar[0]["avatar_image_path"] else None

        # Проверяем наличие Instagram-токена в БД
        query_token = """
            SELECT access_token 
            FROM meta.instagram_business
            WHERE auth_instagram_id = $1
        """
        token_result = await db_conn.execute_query(query_token, (auth_instagram_id,))
        instagram_connected = True if token_result else False

        return templates.TemplateResponse("business-dashboard.html", {
            "request": request,
            "user": current_user,
            "avatar_image_path": avatar_image_path,
            "instagram_connected": instagram_connected
        })
