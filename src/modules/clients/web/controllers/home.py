import os
import time
import jwt
import logging
from jwt import PyJWTError
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity, get_optional_entity

ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

# Отметка времени старта
START_TIME = time.time()

def home(web_router: APIRouter, templates: Jinja2Templates):
    @web_router.get("/we", response_class=HTMLResponse)
    async def landing_page(request: Request):
        return templates.TemplateResponse("lending.html", {"request": request})


    @web_router.get("/", response_class=HTMLResponse)
    async def landing_page(request: Request):
        return templates.TemplateResponse("home.html", {"request": request})


    @web_router.get("/continue")
    async def continue_route(request: Request, current_user=Depends(get_current_entity)):
        """Маршрут для обработки клика по кнопке "Перейти в свой кабинет"
        """
        if current_user:
            role = current_user.get("role")
            if role == "manager":
                return RedirectResponse(url="/manager/dashboard", status_code=303)
            elif role == "business":
                return RedirectResponse(url="/business/agents", status_code=303)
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
                        return RedirectResponse(url="/business/agents", status_code=303)
                except PyJWTError:
                    logging.info("Ошибка декодирования JWT")
            return RedirectResponse(url="/select-role", status_code=303)
        

    @web_router.get("/health")
    async def health():
        """Liveness: всегда 200 (подходит для контейнеров) + basic info
        """
        return JSONResponse({
            "status": "ok",
            "uptime_seconds": round(time.time() - START_TIME, 1),
            "services": { "db": "unknown" }
        })


#     @web_router.get("/ready")
#     async def ready():
#         """Readiness: проверяем подключение к БД (и другие сервисы при желании).
#         Возвращаем 200 если OK, иначе 503.
#         """
#         services = {}
#         overall_ok = True

#         # Проверка БД (асинхронно)
#         try:
#             # Попробуем выполнить лёгкий запрос; используем fetch=False, если у тебя такая сигнатура
#             # Если signature другая, подставь ту, что используешь в проекте.
#             await db_conn.execute_query("SELECT 1", fetch=False)
#             services["db"] = "ok"
#         except Exception as e:
#             services["db"] = f"error: {str(e)[:200]}"
#             overall_ok = False

#         status = 200 if overall_ok else 503
#         payload = {"status": "ok" if overall_ok else "not_ready", "services": services}
#         return JSONResponse(payload, status_code=status)