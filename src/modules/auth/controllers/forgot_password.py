import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.utils.token_serializer import serializer
from src.modules.auth.utils.auth_validators import AuthValidator
from src.modules.common.services.mailer import send_recovery_email
from src.modules.auth.utils.token_security import get_current_user_optional

# Инициализируем контекст для хэширования паролей с использованием bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_forgot_password_router(auth_router: APIRouter, templates):

    # GET – отображает страницу уведомления об отправке письма для восстановления
    @auth_router.get("/forgot-password/success", response_class=HTMLResponse)
    async def forgot_password_success(request: Request, role: str = None):
        message = request.session.pop("message", None)
        return templates.TemplateResponse("forgot-password-success.html", {
            "request": request, 
            "message": message, 
            "role": role
        })

    # Эндпоинт
    endpoint_business = "/business/forgot-password"

    # GET – возвращает страницу восстановления пароля
    @auth_router.get(endpoint_business, response_class=HTMLResponse)
    async def forgot_password_business(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("/business_platform/forgot-password-business.html", {
            "request": request,
            "error": error,
        })

    # POST - обрабатка данных для восстановления пароля бизнеса
    @auth_router.post(endpoint_business)
    async def forgot_password_business(request: Request, phone: str = Form(...)):
        role = "business"
        validator = AuthValidator(endpoint_business)
        response = validator.validate_phone(request, phone)
        if response:
            return response
        
        # Проверяем таблицу businesses
        select_business_query = "SELECT email FROM managers_and_businesses.businesses WHERE phone = $1;"
        business_result = await db_conn.execute_query(select_business_query, params=(phone,))
        if business_result:
            email = business_result[0].get("email")
        else:
            request.session["error"] = "Пользователь с таким номером не найден"
            return RedirectResponse(url=endpoint_business, status_code=303)
        
        if not email:
            request.session["error"] = "Пользователь с таким номером не указал email"
            return RedirectResponse(url=endpoint_business, status_code=303)
        
        # Генерация токена восстановления
        recovery_token = serializer.dumps({"phone": phone})
        
        # Генерация ссылки восстановления на основе роли
        recovery_link = f"https://mxr.kz/business/reset-password?token={recovery_token}"
        
        # Отправка письма
        send_recovery_email(email, recovery_link)
        
        # Маскировка email для отображения
        at_index = email.find("@")
        if at_index > 3:
            masked_email = email[:3] + "****" + email[at_index:]
        else:
            masked_email = "****" + email[at_index:]
        
        # Сохранение сообщения в сессии
        request.session["message"] = f"На почту {masked_email} отправлено сообщение для восстановления пароля"
        request.session["role"] = role
        return RedirectResponse(url="/forgot-password/success?role=business", status_code=303)
    

    # Эндпоинт для менеджера
    endpoint_manager = "/manager/forgot-password"

    # GET – возвращает страницу восстановления пароля
    @auth_router.get(endpoint_manager, response_class=HTMLResponse)
    async def forgot_password_manager(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("/manager_platform/forgot-password-manager.html", {
            "request": request,
            "error": error,
        })
    
    # POST - обрабатка данных для восстановления пароля менеджера
    @auth_router.post(endpoint_manager)
    async def forgot_password_manager(request: Request, phone: str = Form(...)):
        role = "manager"
        validator = AuthValidator(endpoint_manager)
        response = validator.validate_phone(request, phone)
        if response:
            return response

        # Проверяем таблицу managers
        select_manager_query = "SELECT email FROM managers_and_businesses.managers WHERE phone = $1;"
        manager_result = await db_conn.execute_query(select_manager_query, params=(phone,))
        if manager_result:
            email = manager_result[0].get("email")
        else:
            request.session["error"] = "Пользователь с таким номером не найден"
            return RedirectResponse(url=endpoint_manager, status_code=303)
        
        if not email:
            request.session["error"] = "Пользователь с таким номером не указал email"
            return RedirectResponse(url=endpoint_manager, status_code=303)
        
        # Генерация токена восстановления
        recovery_token = serializer.dumps({"phone": phone})
        
        # Генерация ссылки восстановления на основе роли
        recovery_link = f"https://mxr.kz/manager/reset-password?token={recovery_token}"
        
        # Отправка письма
        send_recovery_email(email, recovery_link)
        
        # Маскировка email для отображения
        at_index = email.find("@")
        if at_index > 3:
            masked_email = email[:3] + "****" + email[at_index:]
        else:
            masked_email = "****" + email[at_index:]
        
        # Сохранение сообщения в сессии
        request.session["message"] = f"На почту {masked_email} отправлено сообщение для восстановления пароля"
        request.session["role"] = role
        return RedirectResponse(url="/forgot-password/success?role=manager", status_code=303)