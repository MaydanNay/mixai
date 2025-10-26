from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.ws_router import ws_router
from src.routers.crm_router import crm_router
from src.routers.web_router import web_router
from src.routers.user_router import user_router
from src.routers.auth_router import auth_router
from src.routers.chat_router import mixs_router
from src.routers.google_router import google_router
from src.routers.private_router import private_router
from src.routers.manager_router import manager_router
from src.routers.mixlink_router import mixlink_router
from src.routers.calendar_router import calendar_router
from src.routers.business_router import business_router
from src.routers.agent_router import agent_router
from src.routers.project_router import project_router
from src.routers.notifications_router import notifications_router
from src.routers.knowledge_router import knowledge_router


async def init_routes(app: FastAPI):
    """Инициализация роутеров"""
    
    # Инициализация websocket
    app.include_router(ws_router)

    # Инициализация crm 
    app.include_router(crm_router)

    # Инициализация private
    app.include_router(private_router)

    # Инициализация google
    app.include_router(google_router)

    # Инициализация notifications
    app.include_router(notifications_router)
    app.mount("/notifications", StaticFiles(directory="src/modules/clients/common/notifications/public"), name="notifications")
    
    # Инициализация mixs
    app.include_router(mixs_router)
    app.mount("/chat", StaticFiles(directory="src/modules/clients/chat/public"), name="chat")

    # Инициализация mixs
    app.include_router(calendar_router)
    app.mount("/calendar", StaticFiles(directory="src/modules/clients/calendar/public"), name="calendar")

    # Основная инициализация
    app.mount("/common", StaticFiles(directory="src/modules/clients/common/public"), name="common")

    # Инициализация web 
    app.include_router(web_router)
    app.mount("/web", StaticFiles(directory="src/modules/clients/web/public"), name="web")
    
    # Инициализация auth 
    app.include_router(auth_router)
    app.mount("/auth", StaticFiles(directory="src/modules/auth/auth_mixai/public"), name="auth")    

    # Инициализация user
    app.include_router(user_router)
    app.mount("/user", StaticFiles(directory="src/modules/clients/user_platform/public"), name="user")
    
    # Инициализация manager
    app.include_router(manager_router)
    app.mount("/manager", StaticFiles(directory="src/modules/clients/manager_platform/public"), name="manager")
    
    app.include_router(project_router)
    app.mount("/project", StaticFiles(directory="src/modules/clients/project/public"), name="project")

    app.include_router(knowledge_router)
    app.mount("/knowledge", StaticFiles(directory="src/modules/base/public"), name="knowledge")

    # Инициализация bussiness и agent
    app.include_router(business_router)
    app.include_router(agent_router)
    app.mount("/business", StaticFiles(directory="src/modules/clients/business_platform/public"), name="business")
    app.mount("/store", StaticFiles(directory="src/modules/clients/community_agents/public"), name="store")

    # Инициализация mixlink
    app.include_router(mixlink_router)
    app.mount("/mixlink", StaticFiles(directory="src/modules/mixlink"), name="mixlink")

    # Инициализация для хранения изображений профиля
    app.mount("/uploads_business", StaticFiles(directory=".uploads/business"), name="uploads_business")
    app.mount("/uploads_manager", StaticFiles(directory=".uploads/manager"), name="uploads_manager")
    app.mount("/uploads_posts", StaticFiles(directory=".uploads/posts"), name="uploads_posts")

    app.mount("/uploads", StaticFiles(directory=".uploads"), name="uploads")
    app.mount("/download", StaticFiles(directory=".download"), name="download") 