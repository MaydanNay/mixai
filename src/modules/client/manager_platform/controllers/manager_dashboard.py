import logging
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.utils.token_security import get_current_user_optional

def manager_dashboard(manager_router: APIRouter, templates):
    @manager_router.get("/manager/dashboard", response_class=HTMLResponse)
    async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            request.session["error"] = "Произошла ошибка, current_user пустой, повторите попытку позже"
            return RedirectResponse(url=f"/manager/login", status_code=303)

        user_id = str(current_user["user_id"])
        if user_id == None:
            logging.info("Произошла ошибка в получении user_id, повторите попытку позже")
            return RedirectResponse(url=f"/manager/login", status_code=303)
        
        role = current_user.get("role")
        if role != "manager":
            logging.info(f"Доступ в личный кабинет менеджера доступен только manager")
            return RedirectResponse(url=f"/manager/login", status_code=303)
        
        # Получаем данные профиля, чтобы узнать, установлен ли аватар
        query = """
            SELECT avatar_image_path 
            FROM managers_and_businesses.managers
            WHERE user_id = $1
        """
        result = await db_conn.execute_query(query, (user_id,))
        avatar_image_path = result[0]["avatar_image_path"] if result and result[0]["avatar_image_path"] else None

        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request,
            "user": current_user,
            "avatar_image_path": avatar_image_path
        })