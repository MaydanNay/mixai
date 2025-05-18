import logging
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional
    
def business_dashboard(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/dashboard", response_class=HTMLResponse)
    async def get_business_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Проверяем, является ли пользователь бизнесом
        role = current_user.get("role")
        if role != "business":
            logging.info("Доступ в личный кабинет бизнеса доступен только business")
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Получаем данные профиля, чтобы узнать, установлен ли аватар
        avatar_image = current_user.get("business_profile_avatar_image")
        if avatar_image is None:
            avatar_image = '/common/images/default-avatar.svg'

        return templates.TemplateResponse("business-dashboard.html", {
            "request": request,
            "user": current_user,
            "avatar_image": avatar_image,
        })