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

def manager_login_router(auth_router: APIRouter, templates) -> APIRouter:
    @auth_router.get("/manager/login", response_class=HTMLResponse)
    async def get_login(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("login-manager.html", {"request": request, "error": error})

    @auth_router.post("/manager/login")
    async def post_login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
        role = "manager"
        phone = form_data.username
        password = form_data.password

        result = await db_conn.execute_query("""
            SELECT * FROM role.managers WHERE manager_phone = $1;
        """, params=(phone,))
        if not result:
            request.session["error"] = "Менеджер с таким номером не зарегистрирован"
            return RedirectResponse(url="/manager/login", status_code=303)

        user = result[0]
        stored_hash = user["manager_password"]
        if not pwd_context.verify(password, stored_hash):
            request.session["error"] = "Неверный пароль"
            return RedirectResponse(url="/manager/login", status_code=303)

        # Извлекаем manager_id и mxr из БД
        manager_id = user.get("manager_id")
        mxr = user.get("mxr", "mxr.kz/")
        if not manager_id or not mxr:
            request.session["error"] = "Ошибка извлечения идентификатора пользователя"
            return RedirectResponse(url="/manager/login", status_code=303)

        # Генерируем уникальный токен
        jti = str(uuid.uuid4())
        logger.debug(f"Обновление токена для {role}: {phone}, {manager_id}")

        # Генерируем токены доступа
        token_data = {
            "phone": phone,
            "mxr": mxr,
            "jti": jti,
            "active_role": role,
            "accounts": {
                "user": None,
                "business": None,
                "manager": manager_id,
            }
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        # Сохраняем refresh-token в БД
        try:
            await store_refresh_token(token_data)
        except Exception as e:
            request.session["error"] = f"Ошибка сохранения refresh_token: {str(e)}"
            return RedirectResponse(url="/manager/login", status_code=303)

        # Обновляем manager_id в БД
        await db_conn.execute_query("""
            UPDATE role.managers SET manager_id = $1 WHERE manager_phone = $2;
        """, params=(manager_id, phone))

        response = RedirectResponse(url="/manager/profile", status_code=303)
        await set_cookies(response, {"access_token": access_token, "refresh_token": refresh_token, "role": role})

        return response

    return auth_router
