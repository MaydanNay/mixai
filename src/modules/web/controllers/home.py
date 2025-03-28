import os
import logging
from jose import jwt, JWTError
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.modules.auth.utils.token_security import get_current_user_optional

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

def home(web_router: APIRouter, templates):
    @web_router.get("/", response_class=HTMLResponse)
    async def home(request: Request, current_user=Depends(get_current_user_optional)):
        if current_user is None:
            access_token = request.cookies.get("access_token")
            if access_token:
                try:
                    payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
                    role = payload.get("role")
                    if role == "manager":
                        return RedirectResponse(url="/manager/login", status_code=303)
                    elif role == "business":
                        return RedirectResponse(url="/business/login", status_code=303)
                except JWTError:
                    pass
            return RedirectResponse(url="/select-role", status_code=303)
        
        # Если пользователь авторизован
        role = current_user.get("role")
        if role in "manager":
            return templates.TemplateResponse("/manager-dashboard.html", {"request": request, "user": current_user})
        if role in "business":
            return templates.TemplateResponse("/business-dashboard.html", {"request": request, "user": current_user})
        else:
            logging.info("Неизвестная роль")
            return RedirectResponse(url="/login", status_code=303)