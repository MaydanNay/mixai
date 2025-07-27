import logging
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


def manager_dashboard(manager_router: APIRouter, templates):
    @manager_router.get("/manager/dashboard", response_class=HTMLResponse)
    async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))

        role = current_user.get("role")
        if role != "manager":
            logging.info(f"Доступ в личный кабинет менеджера доступен только manager")
            return RedirectResponse(url="/manager/login", status_code=303)
        
        # Получаем данные профиля, чтобы узнать, установлен ли аватар
        avatar_image = current_user.get("manager_profile_avatar_image")

        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, "user": current_user, "avatar_image": avatar_image, "is_owner": is_owner
        })