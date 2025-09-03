import json
import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, HTTPException, Request, Body

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def bussiness_notifications(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/notifications", response_class=HTMLResponse)
    async def bussiness_notifications(request: Request, current_user: dict = Depends(get_current_entity)):
        """Обработчик для страницы уведомлений бизнеса.
        Отображает шаблон bussiness-notifications.html
        """
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
    
        return templates.TemplateResponse("/business-notifications.html", {"request": request})

