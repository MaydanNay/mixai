import hashlib
import logging
import secrets
from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.auth_validators import AuthValidator
from src.modules.clients.common.services.mailer import send_recovery_email

# Конфиг
RESET_TOKEN_TTL = 3600 

# Эндпоинты
endpoint_business = "/business/forgot-password"

def create_forgot_password_router(auth_router: APIRouter, templates):
    @auth_router.get("/forgot-password/success", response_class=HTMLResponse)
    async def forgot_password_success(request: Request, role: str = None):
        """Отображает страницу уведомления об отправке письма для восстановления"""
        message = request.session.pop("message", None)
        return templates.TemplateResponse("forgot-password-success.html", 
            {"request": request, "message": message, "role": role})

    @auth_router.get(endpoint_business, response_class=HTMLResponse)
    async def forgot_password_business(request: Request):
        """Возвращает страницу восстановления пароля"""
        error = request.session.pop("error", None)
        phone = request.session.pop("phone", "")
        email = request.session.pop("email", "")
        message = request.session.pop("message", None)
        return templates.TemplateResponse("/business_platform/forgot-password-business.html", 
            {"request": request, "error": error, "phone": phone, "email": email, "message": message})

    @auth_router.post(endpoint_business)
    async def forgot_password_business(
        request: Request, phone: str = Form(...), email: str = Form(...)
    ):
        """Обрабатка данных для восстановления пароля бизнеса"""
        role = "business"

        # сохраняем введённые для возврата при ошибке
        request.session["phone"] = phone
        request.session["email"] = email

        validator = AuthValidator(endpoint_business)
        if response := validator.validate_phone(request, phone):
            return response
        
        # Проверяем таблицу businesses
        row = await db_conn.execute_query("""
            SELECT business_email FROM managers_and_businesses.businesses WHERE business_phone = $1;
        """, params=(phone,))
        if not row:
            request.session["error"] = "Телефон не найден"
            return RedirectResponse(url=endpoint_business, status_code=303)

        db_email = row[0].get("business_email")
        if db_email is None or db_email.lower() != email.lower():
            request.session["error"] = "Email не совпадает с данными в системе"
            return RedirectResponse(url=endpoint_business, status_code=303)
        
        # if not business_result or not (email := business_result[0].get("business_email")):
        #     request.session["message"] = "Если аккаунт с таким телефоном есть в системе, вы получите письмо."
        #     return RedirectResponse(url="/forgot-password/success?role=business", status_code=303)

        # Генерируем токен и сохраняем только его хеш
        token = secrets.token_urlsafe(48)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(seconds=RESET_TOKEN_TTL)
        
        # Очищаем старые токены
        await db_conn.execute_query("""
            DELETE FROM auth.password_reset_tokens WHERE user_phone = $1;
        """, params=(phone,))

        # Сохраняем новый
        await db_conn.execute_query("""
            INSERT INTO auth.password_reset_tokens 
               (user_phone, token_hash, expires_at) 
               VALUES ($1, $2, $3);
        """, params=(phone, token_hash, expires))

        # Формируем ссылку и отправляем письмо
        reset_link = f"https://mxr.kz/business/reset-password?token={token}"
        send_recovery_email(email, reset_link)

        # Маскируем email и показываем успех
        at = email.find("@")
        masked = (email[:3] + "****" + email[at:]) if at > 3 else ("****" + email[at:])
        request.session["message"] = f"Письмо для сброса пароля отправлено на {masked}"

        # чистим сохранённые поля, чтобы форма была пустой
        request.session.pop("phone", None)
        request.session.pop("email", None)

        return RedirectResponse(url="/forgot-password/success?role=business", status_code=303)