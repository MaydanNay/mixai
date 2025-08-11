from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def user_dashboard(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/dashboard", response_class=HTMLResponse)
    async def user_dashboard(request: Request):
        """Обработчик для страницы дашборда пользователя"""
        return templates.TemplateResponse("/user-dashboard.html", {"request": request})
