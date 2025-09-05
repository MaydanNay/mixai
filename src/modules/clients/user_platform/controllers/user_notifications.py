from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def user_notifications(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/notifications", response_class=HTMLResponse)
    async def notifications_entry(request: Request, current_user: dict = Depends(get_current_entity)):
        """Универсальная точка входа /notifications:
            - если бизнес-аккаунт -> редирект на /business/notifications
            - если обычный пользователь -> рендер страницы user-notifications.html
        """
        if not current_user:
            request.session["error"] = "Авторизуйтесь, пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Определяем роль
        role = current_user.get("role")
        is_business = role == "business"
        if is_business:
            return RedirectResponse(url="/business/notifications", status_code=303)

        return templates.TemplateResponse("user-notifications.html", {"request": request})