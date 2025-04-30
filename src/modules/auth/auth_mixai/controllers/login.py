import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Request, Depends
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.cookie_utils import set_cookies
from src.modules.auth.auth_mixai.utils.token_security import create_access_token, create_refresh_token, store_refresh_token

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_login_router(auth_router: APIRouter, templates, role: str) -> APIRouter:
    @auth_router.get(f"/{role}/login", response_class=HTMLResponse)
    async def get_login(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse(f"{role}_platform/login-{role}.html", {"request": request, "error": error})

    @auth_router.post(f"/{role}/login")
    async def post_login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
        phone = form_data.username
        password = form_data.password
        table = "businesses" if role == "business" else "managers"

        result = await db_conn.execute_query(
            f"SELECT * FROM managers_and_businesses.{table} WHERE {role}_phone = $1;", 
            params=(phone,))
        if not result:
            error_msg = (
                "Пользователь с таким номером не зарегистрирован"
                if role == "business" else "Менеджер с таким номером не зарегистрирован")
            request.session["error"] = error_msg
            return RedirectResponse(url=f"/{role}/login", status_code=303)

        user = result[0]
        stored_hash = user[f"{role}_password"]
        if not pwd_context.verify(password, stored_hash):
            request.session["error"] = "Неверный пароль"
            return RedirectResponse(url=f"/{role}/login", status_code=303)

        # Извлекаем user_id и mxr из базы данных (business_id или manager_id)
        user_id = user.get(f"{role}_id")
        mxr = user.get("mxr", "mxr.kz/")
        if not user_id or not mxr:
            request.session["error"] = "Ошибка извлечения идентификатора пользователя"
            return RedirectResponse(url=f"/{role}/login", status_code=303)

        # Генерируем уникальный токен
        jti = str(uuid.uuid4())
        logger.debug(f"Обновление токена для {role}: {phone}, {user_id}")

        # Генерируем токены доступа
        token_data = {"phone": phone, "role": role, "mxr": mxr, "user_id": user_id, "jti": jti}
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Сохраняем refresh-token в БД
        try:
            await store_refresh_token(token_data)
        except Exception as e:
            request.session["error"] = f"Ошибка сохранения refresh_token: {str(e)}"
            return RedirectResponse(url=f"/{role}/login", status_code=303)

        # Обновляем user_id в БД (business_id или manager_id)
        await db_conn.execute_query(
            f"UPDATE managers_and_businesses.{table} SET {role}_id = $1 WHERE {role}_phone = $2;", 
            params=(user_id, phone))

        response = RedirectResponse(url=f"/{role}/dashboard", status_code=303)
        await set_cookies(response, {f"access_token": access_token, "refresh_token": refresh_token})

        return response

    return auth_router
