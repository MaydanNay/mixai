import phonenumbers
from uuid import uuid4
from fastapi import APIRouter, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse

from database.db_connection import db_conn
from web.manager_office.auth_manager.cabinet import cabinet
from web.manager_office.auth_manager.forgot_password import forgot_password

auth_router = APIRouter()
templates = Jinja2Templates(directory="web/manager_office/templates")

def validate_phone(phone: str) -> bool:
    try:
        number = phonenumbers.parse(phone, None)
        return phonenumbers.is_valid_number(number)
    except phonenumbers.NumberParseException:
        return False

async def auth_manager(auth_router):
    await cabinet(auth_router, templates)
    await forgot_password(auth_router, templates, validate_phone)

    # GET – возвращает страницу регистрации
    @auth_router.get("/register", response_class=HTMLResponse)
    async def get_register(request: Request):
        return templates.TemplateResponse("register.html", {"request": request})

    # POST – обрабатывает данные регистрации
    @auth_router.post("/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        city: str = Form(...)
    ):
        # Проверка на совпадение паролей
        if password != confirm_password:
            return templates.TemplateResponse(
                "register.html",
                {"request": request, "error": "Пароли не совпадают"}
            )
        # Проверка минимальной длины пароля
        if len(password) < 8:
            return templates.TemplateResponse(
                "register.html",
                {"request": request, "error": "Пароль должен содержать не менее 8 символов"}
            )

        # Проверяем формат номера телефона
        if not validate_phone(phone):
            return templates.TemplateResponse(
                "register.html",
                {"request": request, "error": "Неверный формат номера телефона"}
            )

        # Проверяем, существует ли менеджер с таким номером
        check_query = "SELECT id FROM managers.managers WHERE phone = $1;"
        existing = await db_conn.execute_query(check_query, params=(phone,))
        if existing:
            return templates.TemplateResponse(
                "register.html",
                {"request": request, "error": "Менеджер с таким номером уже существует"}
            )

        # Генерируем уникальный токен для менеджера
        token = str(uuid4())

        # Вставляем нового менеджера в базу данных
        insert_query = """
            INSERT INTO managers.managers (token, username, phone, password, city)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, token, username, phone, city;
        """
        result = await db_conn.execute_query(insert_query, params=(token, username, phone, password, city))
        return RedirectResponse(url="/manager/cabinet", status_code=303)

    # GET – возвращает страницу авторизации
    @auth_router.get("/login", response_class=HTMLResponse)
    async def get_login(request: Request):
        return templates.TemplateResponse("login.html", {"request": request})

    # POST – обрабатывает данные авторизации
    @auth_router.post("/login")
    async def post_login(
        request: Request,
        phone: str = Form(...),
        password: str = Form(...)
    ):
        login_query = "SELECT * FROM managers.managers WHERE phone = $1 AND password = $2;"
        result = await db_conn.execute_query(login_query, params=(phone, password))
        if not result:
            return templates.TemplateResponse(
                "login.html",
                {"request": request, "error": "Неверный логин или пароль"}
            )
        return RedirectResponse(url="/manager/cabinet", status_code=303)