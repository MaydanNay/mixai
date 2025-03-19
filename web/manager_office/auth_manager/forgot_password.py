from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from database.db_connection import db_conn

# Функция валидации номера телефона (предполагается, что она уже реализована)
# def validate_phone(phone: str) -> bool:
#     ...

async def forgot_password(auth_router: APIRouter, templates, validate_phone):
    # GET – возвращает страницу восстановления пароля (ввод номера телефона)
    @auth_router.get("/forgot-password", response_class=HTMLResponse)
    async def forgot_password_get(request: Request):
        return templates.TemplateResponse("forgot_password.html", {"request": request})

    # POST – проверяет наличие пользователя по номеру телефона и перенаправляет на форму установки нового пароля
    @auth_router.post("/forgot-password")
    async def forgot_password_post(request: Request, phone: str = Form(...)):
        # Проверяем формат номера телефона
        if not validate_phone(phone):
            return templates.TemplateResponse(
                "forgot_password.html",
                {"request": request, "error": "Неверный формат номера телефона"}
            )

        # Проверяем, существует ли пользователь с таким номером
        select_query = "SELECT id FROM managers.managers WHERE phone = $1;"
        result = await db_conn.execute_query(select_query, params=(phone,))
        if not result:
            return templates.TemplateResponse(
                "forgot_password.html",
                {"request": request, "error": "Пользователь с таким номером не найден"}
            )

        # Если пользователь найден, перенаправляем на форму для ввода нового пароля
        return RedirectResponse(url=f"/manager/new-password?phone={phone}", status_code=303)

    # GET – отображает форму для ввода нового пароля
    @auth_router.get("/new-password", response_class=HTMLResponse)
    async def new_password_get(request: Request, phone: str = None):
        if phone is None:
            return templates.TemplateResponse(
                "new_password.html",
                {"request": request, "error": "Отсутствует номер телефона"}
            )
        return templates.TemplateResponse("new_password.html", {"request": request, "phone": phone})

    # POST – обновляет пароль в базе данных
    @auth_router.post("/new-password")
    async def new_password_post(request: Request, phone: str = Form(...), new_password: str = Form(...)):
        update_query = "UPDATE managers.managers SET password = $1 WHERE phone = $2;"
        await db_conn.execute_query(update_query, params=(new_password, phone))
        return templates.TemplateResponse(
            "new_password.html",
            {"request": request, "message": "Пароль успешно обновлен"}
        )
