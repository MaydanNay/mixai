from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def user_notifications(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/notifications", response_class=HTMLResponse)
    async def user_notifications(request: Request):
        """Обработчик для страницы уведомлений пользователя"""
        return templates.TemplateResponse("/user-notifications.html", {"request": request})
