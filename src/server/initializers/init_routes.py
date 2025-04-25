from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.crm_router import crm_router
from src.routers.chat_router import mixs_router
from src.routers.private_router import private_router

from src.modules.bots.AI_Consultant.a2a.agent_server import foryouflowers_server
from src.modules.clients.agents.agent_server import maydan_server

# Инициализируем роутеры
async def init_routes(app: FastAPI):
    app.include_router(crm_router)
    app.include_router(private_router)

    # Инициализация chat 
    app.include_router(foryouflowers_server)
    app.mount("/a2a/foryouflowers", StaticFiles(directory="src/modules/bots/AI_consultant/a2a/"), name="foryouflowers_server")

    # app.include_router(maydan_server)
    # app.mount("/a2a/maydan", StaticFiles(directory="src/modules/clients/agents"), name="maydan_server")



    app.include_router(mixs_router)
    app.mount("/chat", StaticFiles(directory="src/modules/clients/chat/public"), name="chat")