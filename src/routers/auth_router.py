from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.auth.auth_users.controllers.login import user_login_router
from src.modules.auth.auth_users.controllers.register import user_register_router

from src.modules.auth.auth_mixai.controllers.select_role import select_role
from src.modules.auth.auth_business.controllers.business_login import business_login_router
from src.modules.auth.auth_business.controllers.business_register import business_register_router
from src.modules.auth.auth_manager.controllers.manager_login import manager_login_router
from src.modules.auth.auth_manager.controllers.manager_register import manager_register_router

from src.modules.auth.auth_mixai.controllers.forgot_password import create_forgot_password_router
from src.modules.auth.auth_mixai.controllers.new_password import new_password

from src.modules.auth.auth_pasiflora.controllers.auth_pasiflora import auth_pasiflora
from src.modules.auth.whatsapp.whatsapp import whatsapp_init

# Создаем экземпляр APIRouter
auth_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/auth/auth_mixai/public/html")

# Добавляем еще несколько директорий
templates.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/auth/auth_mixai/public/html"),
    FileSystemLoader("src/modules/auth/auth_users/public/html"),
    FileSystemLoader("src/modules/auth/auth_business/public/html"),
    FileSystemLoader("src/modules/auth/auth_manager/public/html"),
    FileSystemLoader("src/modules/clients/business_platform/public/html"),
    FileSystemLoader("src/modules/clients/manager_platform/public/html"),
])

pasiflora_templates = Jinja2Templates(directory="src/modules/auth/auth_pasiflora/public/html")

# Регистрируем маршруты авторизации
user_login_router(auth_router, templates)
user_register_router(auth_router, templates)

select_role(auth_router, templates)

business_register_router(auth_router, templates)
business_login_router(auth_router, templates)

manager_login_router(auth_router, templates)
manager_register_router(auth_router, templates)

create_forgot_password_router(auth_router, templates)
new_password(auth_router, templates)

auth_pasiflora(auth_router, pasiflora_templates)

whatsapp_init(auth_router, templates)
