from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.crm_router import crm_router
from src.routers.private_router import private_router

# Инициализируем роутеры
async def init_routes(app: FastAPI):
    app.include_router(crm_router)
    app.include_router(private_router)