from fastapi import APIRouter

from src.routers.private.init_crm import crm

# Создаем экземпляр APIRouter
crm_router = APIRouter(prefix="/crm", tags=["CRMIntegration"])

# Подключаем маршруты private
crm(crm_router)
