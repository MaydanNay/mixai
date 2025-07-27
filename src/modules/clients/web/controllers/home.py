import os
import logging
import jwt
from jwt import PyJWTError
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity, get_optional_entity

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

def home(web_router: APIRouter, templates: Jinja2Templates):
    # Маршрут для отображения главной страницы
    @web_router.get("/", response_class=HTMLResponse)
    async def landing_page(request: Request, current_user=Depends(get_optional_entity)):
        if current_user:
            role = current_user.get("role")
        else:
            role = "user"
        return templates.TemplateResponse("home.html", {"request": request, "role": role})
    
    # Маршрут для обработки клика по кнопке "Перейти в свой кабинет"
    @web_router.get("/continue")
    async def continue_route(request: Request, current_user=Depends(get_current_entity)):
        if current_user:
            role = current_user.get("role")
            if role == "manager":
                return RedirectResponse(url="/manager/dashboard", status_code=303)
            elif role == "business":
                return RedirectResponse(url="/business/agent", status_code=303)
            else:
                logging.info(f"Неизвестная роль: {role}")
                return RedirectResponse(url="/select-role", status_code=303)
        else:
            access_token = request.cookies.get(f"access_token")
            if access_token:
                try:
                    payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
                    role = payload.get("role")
                    if role == "manager":
                        return RedirectResponse(url="/manager/dashboard", status_code=303)
                    elif role == "business":
                        return RedirectResponse(url="/business/agent", status_code=303)
                except PyJWTError:
                    logging.info("Ошибка декодирования JWT")
            return RedirectResponse(url="/select-role", status_code=303)