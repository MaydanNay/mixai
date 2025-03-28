from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

def bussiness_notifications(business_router: APIRouter, templates):
    @business_router.get("/bussiness-notifications", response_class=HTMLResponse)
    async def bbussiness_notifications(request: Request):
        """
        Обработчик для страницы уведомлений бизнеса.
        Отображает шаблон bussiness_notifications.html
        """
        return templates.TemplateResponse("/bussiness-notifications.html", {"request": request})
