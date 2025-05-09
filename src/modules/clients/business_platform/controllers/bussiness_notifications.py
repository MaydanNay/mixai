from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def bussiness_notifications(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/notifications", response_class=HTMLResponse)
    async def bussiness_notifications(request: Request):
        """Обработчик для страницы уведомлений бизнеса.
        Отображает шаблон bussiness-notifications.html
        """
        return templates.TemplateResponse("/business-notifications.html", {"request": request})
