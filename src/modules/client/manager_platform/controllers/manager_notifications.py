from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

def manager_notifications(manager_router: APIRouter, templates):
    @manager_router.get("/manager-notifications", response_class=HTMLResponse)
    async def manager_notifications(request: Request):
        """
        Обработчик для страницы уведомлений бизнеса.
        Отображает шаблон manager_notifications.html
        """
        return templates.TemplateResponse("/manager-notifications.html", {"request": request})
