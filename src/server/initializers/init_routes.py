import os
from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.crm_router import crm_router

from src.routers.web_router import web_router
from src.routers.auth_router import auth_router
from src.routers.chat_router import mixs_router
from src.routers.private_router import private_router
from src.routers.manager_router import manager_router
from src.routers.business_router import business_router
from src.routers.mixlink_router import mixlink_router

async def init_routes(app: FastAPI):
    """Инициализация роутеров"""
    
    # Список директорий, которые будут монтироваться
    dirs_to_create = [
        ".uploads/business_profile",
        ".uploads/manager_profile",
        ".uploads",
        ".download",
    ]

    # Создаём все необходимые директории, если их нет
    for d in dirs_to_create:
        os.makedirs(d, exist_ok=True)

    # Инициализация crm 
    app.include_router(crm_router)

    # Инициализация private
    app.include_router(private_router)

    # Инициализация mixs
    app.include_router(mixs_router)
    app.mount("/chat", StaticFiles(directory="src/modules/clients/chat/public"), name="chat")

    # Основная инициализация
    app.mount("/common", StaticFiles(directory="src/modules/clients/common/public"), name="common")

    # Инициализация web 
    app.include_router(web_router)
    app.mount("/web", StaticFiles(directory="src/modules/clients/web/public"), name="web")
    
    # Инициализация auth 
    app.include_router(auth_router)
    app.mount("/auth", StaticFiles(directory="src/modules/auth/auth_mixai/public"), name="auth")
    
    # Инициализация manager
    # app.include_router(manager_router)
    # app.mount("/manager", StaticFiles(directory="src/modules/clients/manager_platform/public"), name="manager")
    
    # Инициализация mixlink
    # app.mount("/business/mixlink", StaticFiles(directory="src/modules/mixlink"), name="business_mixlink")

    # Инициализация bussiness
    app.include_router(business_router)
    app.mount("/business", StaticFiles(directory="src/modules/clients/business_platform/public"), name="business")

    # Инициализация mixlink
    app.include_router(mixlink_router)
    app.mount("/mixlink", StaticFiles(directory="src/modules/mixlink"), name="mixlink")

    # Инициализация для хранения изображений профиля
    app.mount("/uploads_business", StaticFiles(directory=".uploads/business_profile"), name="uploads_business")
    app.mount("/uploads_manager", StaticFiles(directory=".uploads/manager_profile"), name="uploads_manager")

    app.mount("/uploads", StaticFiles(directory=".uploads"), name="uploads")
    app.mount("/download", StaticFiles(directory=".download"), name="download") 