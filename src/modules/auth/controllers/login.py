import uuid
import logging
from passlib.context import CryptContext
from fastapi import APIRouter, Request, Depends
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.utils.token_security import create_access_token

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_login_router(auth_router: APIRouter, templates, role: str) -> APIRouter:
    
    # GET
    @auth_router.get(f"/{role}/login", response_class=HTMLResponse)
    async def get_login(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse(f"{role}_platform/login-{role}.html", {"request": request, "error": error})

    # POST
    @auth_router.post(f"/{role}/login")
    async def post_login(
        request: Request,
        form_data: OAuth2PasswordRequestForm = Depends()
    ):
        phone = form_data.username
        password = form_data.password
        table = "businesses" if role == "business" else "managers"
        login_query = f"SELECT * FROM managers_and_businesses.{table} WHERE phone = $1;"
        result = await db_conn.execute_query(login_query, params=(phone,))
        if not result:
            error_msg = (
                "Пользователь с таким номером не зарегистрирован"
                if role == "business"
                else "Менеджер с таким номером не зарегистрирован"
            )
            request.session["error"] = error_msg
            return RedirectResponse(url=f"/{role}/login", status_code=303)

        user = result[0]
        stored_hash = user["password"]
        if not pwd_context.verify(password, stored_hash):
            request.session["error"] = "Неверный пароль"
            return RedirectResponse(url=f"/{role}/login", status_code=303)

        unique_token = str(uuid.uuid4())
        access_token = create_access_token(data={"sub": phone, "role": role, "jti": unique_token})
        logger.debug(f"Обновление токена для {role}: phone={phone}, новый token={unique_token}")

        update_query = f"UPDATE managers_and_businesses.{table} SET user_id = $1 WHERE phone = $2;"
        await db_conn.execute_query(update_query, params=(unique_token, phone))

        response = RedirectResponse(url=f"/{role}/dashboard", status_code=303)
        response.set_cookie(key="access_token", value=access_token, httponly=True, max_age=60*60*24*30, secure=False, samesite="lax")
        return response

    return auth_router
