from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.web_router import web_router
from src.routers.bot_router import bot_router
from src.routers.auth_router import auth_router
from src.routers.chat_router import mixs_router
from src.routers.admin_router import admin_router
from src.routers.private_router import private_router
from src.routers.manager_router import manager_router
from src.routers.business_router import business_router

async def init_routes(app: FastAPI):
    # Инициализация private
    app.include_router(private_router)

    # Основная инициализация
    app.mount("/common", StaticFiles(directory="src/modules/common/public"), name="common")

    # Инициализация web 
    app.include_router(web_router)
    app.mount("/web", StaticFiles(directory="src/modules/web/public"), name="web")

    # Инициализация bot 
    app.include_router(bot_router)
    app.mount("/bot", StaticFiles(directory="src/modules/bot/views/public"), name="bot")
    
    # Инициализация chat 
    app.include_router(mixs_router)
    app.mount("/chat", StaticFiles(directory="src/modules/mixs/chat/public"), name="chat")
    app.mount("/calendar", StaticFiles(directory="src/modules/mixs/calendar/public"), name="calendar")
    
    # Инициализация auth 
    app.include_router(auth_router)
    app.mount("/auth", StaticFiles(directory="src/modules/auth/auth_mixai/public"), name="auth")
    
    # Инициализация admin
    app.include_router(admin_router)
    app.mount("/admin", StaticFiles(directory="src/modules/client/admin_platform"), name="admin")
    
    # Инициализация manager
    app.include_router(manager_router)
    app.mount("/manager", StaticFiles(directory="src/modules/client/manager_platform/public"), name="manager")
    
    # Инициализация bussiness
    app.include_router(business_router)
    app.mount("/business", StaticFiles(directory="src/modules/client/business_platform/public"), name="business")

    # Инициализация для хранения изображений профиля
    app.mount("/uploads_business", StaticFiles(directory=".uploads/business_profile"), name="uploads_business")
    app.mount("/uploads_manager", StaticFiles(directory=".uploads/manager_profile"), name="uploads_manager")