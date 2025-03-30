import logging
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.utils.token_security import get_current_user_optional


def business_dashboard(business_router: APIRouter, templates):
    @business_router.get("/business/dashboard", response_class=HTMLResponse)
    # async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
    #     if current_user is None:
    #         return RedirectResponse(url=f"/business/login", status_code=303)

    #     role = current_user.get("role")
    #     if role != "business":
    #         logging.info(f"Доступ в личный кабинет бизнеса доступен только business")
    #         return RedirectResponse(url=f"/business/login", status_code=303)
        
    #     # Получаем данные профиля, чтобы узнать, установлен ли аватар
    #     query = """
    #         SELECT avatar_image_path 
    #         FROM managers_and_businesses.business_profiles
    #         WHERE user_id = $1
    #     """
    #     result = await db_conn.execute_query(query, (current_user["id"],))
    #     avatar_image_path = result[0]["avatar_image_path"] if result and result[0]["avatar_image_path"] else None

    #     return templates.TemplateResponse("business-dashboard.html", {
    #         "request": request,
    #         "user": current_user,
    #         "avatar_image_path": avatar_image_path
    #     })


    async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)

        role = current_user.get("role")
        if role != "business":
            logging.info("Доступ в личный кабинет бизнеса доступен только business")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Получаем данные профиля, чтобы узнать, установлен ли аватар
        query_avatar = """
            SELECT avatar_image_path 
            FROM managers_and_businesses.business_profiles
            WHERE user_id = $1
        """
        result_avatar = await db_conn.execute_query(query_avatar, (current_user["id"],))
        avatar_image_path = result_avatar[0]["avatar_image_path"] if result_avatar and result_avatar[0]["avatar_image_path"] else None

        # Проверяем наличие Instagram-токена в БД
        query_token = """
            SELECT id 
            FROM meta.instagram_tokens
            WHERE instagram_user_id = $1
        """
        token_result = await db_conn.execute_query(query_token, (current_user["id"],))
        instagram_connected = True if token_result else False

        return templates.TemplateResponse("business-dashboard.html", {
            "request": request,
            "user": current_user,
            "avatar_image_path": avatar_image_path,
            "instagram_connected": instagram_connected
        })
