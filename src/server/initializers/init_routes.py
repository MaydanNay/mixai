from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.private_router import private_router

async def init_routes(app: FastAPI):
    # Инициализация private
    app.include_router(private_router)