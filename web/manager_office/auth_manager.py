import re
import string
import phonenumbers
from uuid import uuid4
from passlib.context import CryptContext
from fastapi import APIRouter, Request, Form
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader
from fastapi.responses import HTMLResponse, RedirectResponse
from email_validator import validate_email, EmailNotValidError

from database.db_connection import db_conn
from web.manager_office.cabinet import cabinet
from web.manager_office.forgot_password import forgot_password

# Инициализируем контекст для хэширования паролей с использованием bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

auth_router = APIRouter()

template_dirs = [
    "web/manager_office/templates",
    "web/shared/templates"
]

env = Environment(loader=FileSystemLoader(template_dirs))
templates = Jinja2Templates(env=env)

def validate_phone(phone: str) -> bool:
    try:
        number = phonenumbers.parse(phone, None)
        return phonenumbers.is_valid_number(number)
    except phonenumbers.NumberParseException:
        return False

async def auth_manager(auth_router):
    await cabinet(auth_router, templates)
    await forgot_password(auth_router, templates, validate_phone)

    # GET - возвращает страницу регистрации
    @auth_router.get("/register", response_class=HTMLResponse)
    async def get_register(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("register.html", {"request": request, "error": error})

    # POST - обрабатывает данные регистрации
    @auth_router.post("/register")
    async def post_register(
        request: Request,
        username: str = Form(...),
        phone: str = Form(...),
        email: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
    ):
        # Проверка на совпадение паролей
        if password != confirm_password:
            request.session["error"] = "Пароли не совпадают"
            return RedirectResponse(url="/manager/register", status_code=303)
        
        # Проверка минимальной длины пароля
        if len(password) < 8:
            request.session["error"] = "Пароль должен содержать не менее 8 символов"
            return RedirectResponse(url="/manager/register", status_code=303)
        
        # Проверка допустимых символов (только латинские буквы, цифры и спецсимволы)
        allowed_chars = set(string.ascii_letters + string.digits + string.punctuation)
        if any(c not in allowed_chars for c in password):
            request.session["error"] = "Пароль может содержать только латинские буквы, цифры и спецсимволы"
            return RedirectResponse(url="/manager/register", status_code=303)
        
        # Проверка наличия хотя бы одной латинской буквы
        if not re.search(r"[A-Za-z]", password):
            request.session["error"] = "Пароль должен содержать хотя бы одну латинскую букву"
            return RedirectResponse(url="/manager/register", status_code=303)
        
        # Проверка наличия хотя бы одной цифры
        if not re.search(r"\d", password):
            request.session["error"] = "Пароль должен содержать хотя бы одну цифру"
            return RedirectResponse(url="/manager/register", status_code=303)
        
        # Проверка корректного формата email
        try:
            valid = validate_email(email)
            email = valid.email
        except EmailNotValidError as e:
            request.session["error"] = f"Неверный формат email: {str(e)}"
            return RedirectResponse(url="/manager/register", status_code=303)

        # Добавляем проверку домена email
        if not (email.endswith("@gmail.com") or email.endswith("@mail.com")):
            request.session["error"] = "Email должен быть с доменом @gmail.com или @mail.com"
            return RedirectResponse(url="/manager/register", status_code=303)

        # Проверяем формат номера телефона
        if not validate_phone(phone):
            request.session["error"] = "Вы ввели неправильный номер телефона"
            return RedirectResponse(url="/manager/register", status_code=303)

        # Проверяем, существует ли менеджер с таким номером
        check_query = "SELECT id FROM managers.managers WHERE phone = $1;"
        existing = await db_conn.execute_query(check_query, params=(phone,))
        if existing:
            request.session["error"] = "Менеджер с таким номером уже существует"
            return RedirectResponse(url="/manager/register", status_code=303)

        # Генерируем уникальный токен для менеджера
        token = str(uuid4())
        
        # Хэшируем пароль
        hashed_password = pwd_context.hash(password)

        # Вставляем нового менеджера в базу данных, сохраняем хэш пароля
        insert_query = """
            INSERT INTO managers.managers (token, username, phone, email, password)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, token, username, email, phone;
        """
        await db_conn.execute_query(insert_query, params=(token, username, phone, email, hashed_password))
        return RedirectResponse(url="/manager/", status_code=303)

    # GET - возвращает страницу авторизации
    @auth_router.get("/login", response_class=HTMLResponse)
    async def get_login(request: Request):
        error = request.session.pop("error", None)
        return templates.TemplateResponse("login.html", {"request": request, "error": error})

    # POST – обрабатывает данные авторизации
    @auth_router.post("/login")
    async def post_login(
        request: Request,
        phone: str = Form(...),
        password: str = Form(...)
    ):
        # Получаем данные менеджера по номеру телефона
        login_query = "SELECT * FROM managers.managers WHERE phone = $1;"
        result = await db_conn.execute_query(login_query, params=(phone,))
        if not result:
            request.session["error"] = "Менеджер с таким номером не зарегистрирован"
            return RedirectResponse(url="/manager/login", status_code=303)
        
        # Извлекаем хэш пароля
        stored_hash = result[0]["password"] if isinstance(result[0], dict) else result[0][5]
        
        # Проверяем пароль
        if not pwd_context.verify(password, stored_hash):
            request.session["error"] = "Неверный пароль"
            return RedirectResponse(url="/manager/login", status_code=303)

        # Сохраняем информацию о пользователе в сессии
        request.session["user"] = phone
        
        return RedirectResponse(url="/manager/", status_code=303)
