from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.auth.controllers.select_role import select_role
from src.modules.auth.controllers.login import create_login_router
from src.modules.auth.controllers.register import create_register_router
from src.modules.auth.controllers.forgot_password import create_forgot_password_router

# Создаем экземпляр APIRouter
auth_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/auth/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/auth/public/html"),
    FileSystemLoader("src/modules/client/business_platform/public/html"),
    FileSystemLoader("src/modules/client/manager_platform/public/html")
])

# Регистрируем маршруты авторизации
select_role(auth_router, templates)

for role in ["business", "manager"]:
    create_login_router(auth_router, templates, role)
    create_register_router(auth_router, templates, role)

create_forgot_password_router(auth_router, templates)