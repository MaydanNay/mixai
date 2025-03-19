# from fastapi import FastAPI, HTTPException, Request
# from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
# import httpx
# import uvicorn

# app = FastAPI()

# # Параметры вашего Instagram-приложения
# CLIENT_ID = "1157237169175007"
# CLIENT_SECRET = "f314f7f91eca4636640757b4c2932a40"
# REDIRECT_URI = 'http://localhost:8000/callback'

# # URL для авторизации и получения токена
# AUTHORIZATION_BASE_URL = 'https://api.instagram.com/oauth/authorize'
# TOKEN_URL = 'https://api.instagram.com/oauth/access_token'

# # Запрашиваемые области доступа (scope)
# SCOPES = 'instagram_business_basic instagram_business_manage_messages'

# # Простой in-memory storage для примера (не использовать в production!)
# session = {}

# @app.get("/", response_class=HTMLResponse)
# async def home():
#     return '<h2>Добро пожаловать!</h2><a href="/login">Войти через Instagram</a>'

# @app.get("/login")
# async def login():
#     # Формирование URL для авторизации
#     auth_url = (
#         f"{AUTHORIZATION_BASE_URL}"
#         f"?client_id={CLIENT_ID}"
#         f"&redirect_uri={REDIRECT_URI}"
#         f"&scope={SCOPES}"
#         f"&response_type=code"
#     )
#     return RedirectResponse(auth_url)

# @app.get("/callback")
# async def callback(code: str = None):
#     if not code:
#         raise HTTPException(status_code=400, detail="Код авторизации не получен")
    
#     data = {
#         "client_id": CLIENT_ID,
#         "client_secret": CLIENT_SECRET,
#         "grant_type": "authorization_code",
#         "redirect_uri": REDIRECT_URI,
#         "code": code,
#     }
#     async with httpx.AsyncClient() as client:
#         response = await client.post(TOKEN_URL, data=data)
    
#     token_info = response.json()
#     access_token = token_info.get("access_token")
#     user_id = token_info.get("user_id")
    
#     if not access_token:
#         raise HTTPException(status_code=400, detail="Не удалось получить токен доступа")
    
#     # Сохраняем токен и идентификатор пользователя (для демонстрации)
#     session["access_token"] = access_token
#     session["user_id"] = user_id

#     return JSONResponse({
#         "message": "Успешная авторизация!",
#         "access_token": access_token,
#         "user_id": user_id
#     })

# @app.get("/send_message")
# async def send_message():
#     access_token = session.get("access_token")
#     user_id = session.get("user_id")
    
#     if not access_token or not user_id:
#         return RedirectResponse(url="/login")
    
#     # Пример запроса к конечной точке обмена сообщениями
#     # Замените RECIPIENT_INSTAGRAM_ID на реальный ID получателя
#     url = f"https://graph.instagram.com/{user_id}/messages"
#     payload = {
#         "recipient": "RECIPIENT_INSTAGRAM_ID",
#         "message": "Привет, это тестовое сообщение от API Instagram через FastAPI!",
#         "access_token": access_token
#     }
#     async with httpx.AsyncClient() as client:
#         response = await client.post(url, data=payload)
    
#     return JSONResponse(response.json())

# if __name__ == "__main__":
#     uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
