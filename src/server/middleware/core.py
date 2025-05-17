import os
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

def core_middleware(app):

    # CORSMiddleware: разрешаем все origin для разработки
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['https://mxr.kz'],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # # SessionMiddleware: настройка сессий
    # app.add_middleware(
    #     SessionMiddleware,
    #     secret_key=os.getenv("SECRET_KEY", "default-secret-key"),
    #     max_age=604800,
    #     https_only=True,
    #     same_site="lax",
    #     httponly=True
    # )

