from passlib.context import CryptContext
from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from database.db_connection import db_conn
from web.manager_office.config import serializer
from web.manager_office.send_email import send_recovery_email

# Инициализируем контекст для хэширования паролей с использованием bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def forgot_password(auth_router: APIRouter, templates, validate_phone):
    # GET – возвращает страницу восстановления пароля
    @auth_router.get("/forgot-password", response_class=HTMLResponse)
    async def forgot_password_get(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("forgot-password.html", {"request": request, "error": error, "phone": ""})

    # GET – отображает страницу уведомления об отправке письма для восстановления
    @auth_router.get("/forgot-password/success", response_class=HTMLResponse)
    async def forgot_password_success(request: Request):
        message = request.session.pop("message", None)
        return templates.TemplateResponse("forgot-password-success.html", {"request": request, "message": message})

    @auth_router.post("/forgot-password")
    async def forgot_password_post(request: Request, phone: str = Form(...)):
        # Проверяем формат номера телефона
        if not validate_phone(phone):
            request.session["error"] = "Неверный формат номера телефона"
            return RedirectResponse(url="/manager/forgot-password", status_code=303)

        # Ищем email по номеру телефона в таблице managers.managers
        select_query = "SELECT email FROM managers.managers WHERE phone = $1;"
        result = await db_conn.execute_query(select_query, params=(phone,))
        if not result:
            request.session["error"] = "Пользователь с таким номером не найден"
            return RedirectResponse(url="/manager/forgot-password", status_code=303)
        
        # Получаем email пользователя
        email = result[0].get("email") if isinstance(result[0], dict) else result[0][0]
        if not email:
            request.session["error"] = "Пользователь с таким номером не указал email"
            return RedirectResponse(url="/manager/forgot-password", status_code=303)
        
        # Генерация токена восстановления с помощью URLSafeTimedSerializer
        recovery_token = serializer.dumps({"phone": phone})
        
        # Ссылка для восстановления пароля
        recovery_link = f"https://mxr.kz/manager/reset-password?token={recovery_token}"
        
        # Отправка письма
        send_recovery_email(email, recovery_link)
        
        # Маскируем email, показывая первые 3 символа и домен
        at_index = email.find("@")
        if at_index > 3:
            masked_email = email[:3] + "****" + email[at_index:]
        else:
            masked_email = "****" + email[at_index:]
        
        # Сохраняем сообщение об успешной отправке в сессии
        request.session["message"] = f"На почту {masked_email} отправлено сообщение для восстановления пароля"
        return RedirectResponse(url="/manager/forgot-password/success", status_code=303)
