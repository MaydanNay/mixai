from fastapi import APIRouter

from src.routers.private.images import images
from src.routers.private.poster_webhook import poster_webhook
from src.modules.auth.waba.waba_webhook import webhook_whatsapp
from src.modules.auth.instagram.instagram_webhook import webhook_instagram
from src.modules.auth.auth_mixai.controllers.tokens import refresh_tokens
from src.modules.auth.instagram.auth_instagram.auth_instagram import auth_instagram
from src.modules.auth.waba.auth_waba.waba_auth import auth_whatsapp
from src.modules.auth.waba.waba_chats import chats_waba

from src.modules.auth.waba.auth_waba.waba_deauth import deauth_waba
from src.modules.auth.instagram.auth_instagram.deauth_insta import deauth_insta

# Создаем экземпляр APIRouter
private_router = APIRouter()

# Подключаем маршруты private
images(private_router)
poster_webhook(private_router)
webhook_whatsapp(private_router)
webhook_instagram(private_router)
refresh_tokens(private_router)
auth_instagram(private_router)
auth_whatsapp(private_router)
chats_waba(private_router)

deauth_waba(private_router)
deauth_insta(private_router)

