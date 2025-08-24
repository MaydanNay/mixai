from fastapi import APIRouter

from src.routers.private.files import files
from src.routers.private.poster_webhook import poster_webhook
from src.modules.auth.waba.waba_webhook import waba_webhook
from src.modules.auth.whatsapp.whatsapp_webhook import whatsapp_webhook
from src.modules.auth.instagram.instagram_webhook import webhook_instagram
from src.modules.auth.instagram.auth_instagram.auth_instagram import auth_instagram
from src.modules.auth.waba.auth_waba.waba_auth import auth_whatsapp

from src.modules.auth.waba.auth_waba.waba_deauth import deauth_waba
from src.modules.auth.instagram.auth_instagram.deauth_insta import deauth_insta

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
files(private_router)
poster_webhook(private_router)
waba_webhook(private_router)
whatsapp_webhook(private_router)
webhook_instagram(private_router)
auth_instagram(private_router)
auth_whatsapp(private_router)

deauth_waba(private_router)
deauth_insta(private_router)

