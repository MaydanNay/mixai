from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def user_dashboard(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/dashboard", response_class=HTMLResponse)
    async def user_dashboard(request: Request, current_user: dict = Depends(get_current_entity)):
        """Обработчик для страницы дашборда пользователя"""
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=302)
            
        is_owner = bool(current_user.get("mxr"))
        is_manager = bool(current_user.get("is_manager"))

        return templates.TemplateResponse("/user-dashboard.html", {
            "request": request, "is_owner": is_owner, "main_agent": True, "is_manager": is_manager,
        })
