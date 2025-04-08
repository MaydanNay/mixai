# from passlib.context import CryptContext
# from fastapi.responses import HTMLResponse
# from fastapi import APIRouter, Request, Form
# from itsdangerous import BadSignature, SignatureExpired

# from src.database.db_connection import db_conn
# from web.auth.security import serializer

# # Инициализируем контекст для хэширования паролей с использованием bcrypt
# pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# async def new_password(auth_router: APIRouter, templates):
#     # GET – отображает форму для ввода нового пароля.
#     @auth_router.get("/new-password", response_class=HTMLResponse)
#     async def new_password_get(request: Request, token: str = None):
#         if token is None:
#             return templates.TemplateResponse(
#                 "new-password.html",
#                 {"request": request, "error": "Отсутствует токен"}
#             )
#         try:
#             data = serializer.loads(token, max_age=3600)
#         except (SignatureExpired, BadSignature):
#             return templates.TemplateResponse(
#                 "new-password.html",
#                 {"request": request, "error": "Неверный или просроченный токен"}
#             )
#         phone = data.get("phone")
#         return templates.TemplateResponse("new-password.html", {"request": request, "phone": phone})

#     # POST – обновляет пароль в базе данных
#     @auth_router.post("/new-password")
#     async def new_password_post(
#         request: Request,
#         phone: str = Form(...),
#         new_password: str = Form(...),
#         confirm_password: str = Form(...)
#     ):
#         # Проверяем, совпадают ли пароли
#         if new_password != confirm_password:
#             return templates.TemplateResponse(
#                 "new-password.html",
#                 {"request": request, "phone": phone, "error": "Пароли не совпадают"}
#             )
        
#         # Хэшируем новый пароль
#         hashed_password = pwd_context.hash(new_password)
        
#         # Обновляем пароль в базе данных
#         update_query = "UPDATE managers_and_clients.managers SET password = $1 WHERE phone = $2;"
#         await db_conn.execute_query(update_query, params=(hashed_password, phone))
        
#         # После успешного обновления пароля возвращаем окно уведомления
#         return templates.TemplateResponse("password-changed.html", {"request": request})
