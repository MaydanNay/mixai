import os
import logging
from jose import jwt, JWTError
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

ALGORITHM = os.getenv("ALGORITHM", "HS256")
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key")

def home(web_router: APIRouter, templates: Jinja2Templates):
    # Маршрут для отображения главной страницы
    @web_router.get("/", response_class=HTMLResponse)
    async def landing_page(request: Request):
        return templates.TemplateResponse("home.html", {"request": request})
    
    # Маршрут для обработки клика по кнопке "Перейти в свой кабинет"
    @web_router.get("/continue")
    async def continue_route(request: Request, current_user=Depends(get_current_user_optional)):
        if current_user:
            role = current_user.get("role")
            if role == "manager":
                return RedirectResponse(url="/manager/dashboard", status_code=303)
            elif role == "business":
                return RedirectResponse(url="/business/dashboard", status_code=303)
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
                        return RedirectResponse(url="/business/dashboard", status_code=303)
                except JWTError:
                    logging.info("Ошибка декодирования JWT")
            return RedirectResponse(url="/select-role", status_code=303)
















# def home(web_router: APIRouter, templates: Jinja2Templates):
#     @web_router.get("/", response_class=HTMLResponse)
#     async def home(request: Request, current_user=Depends(get_current_user_optional)):
#         if current_user is None:
#             access_token = request.cookies.get("access_token")
#             if access_token:
#                 try:
#                     payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
#                     role = payload.get("role")
#                     if role == "manager":
#                         return RedirectResponse(url="/manager/login", status_code=303)
#                     elif role == "business":
#                         return RedirectResponse(url="/business/login", status_code=303)
#                 except JWTError:
#                     pass 

#             return RedirectResponse(url="/select-role", status_code=303)
#         return templates.TemplateResponse("home.html", {"request": request})





# # def home(web_router: APIRouter, templates):
# #     @web_router.get("/", response_class=HTMLResponse)
# #     async def home(request: Request, current_user=Depends(get_current_user_optional)):
# #         if current_user is None:
# #             access_token = request.cookies.get("access_token")
# #             if access_token:
# #                 try:
# #                     payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
# #                     role = payload.get("role")
# #                     if role == "manager":
# #                         return RedirectResponse(url="/manager/login", status_code=303)
# #                     elif role == "business":
# #                         return RedirectResponse(url="/business/login", status_code=303)
# #                 except JWTError:
# #                     pass 

# #             return RedirectResponse(url="/select-role", status_code=303)
        
# #         # Если пользователь авторизован
# #         role = current_user.get("role")
# #         if role in "manager":
# #             return templates.TemplateResponse("/manager-dashboard.html", {"request": request, "user": current_user})
# #         if role in "business":
# #             return templates.TemplateResponse("/business-dashboard.html", {"request": request, "user": current_user})
# #         else:
# #             logging.info("Неизвестная роль")
# #             return RedirectResponse(url="/login", status_code=303)