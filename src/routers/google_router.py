from fastapi import APIRouter

from src.modules.gmail.gmail_oauth import gmail_google

# Создаем экземпляр APIRouter
google_router = APIRouter()

# Регистрируем маршруты
gmail_google(google_router)