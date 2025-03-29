from fastapi import APIRouter, Request

# Функция-заглушка для генерации ответа от чат-бота
def get_ai_response(user_message: str) -> str:
    # Здесь можно интегрировать реальный AI, например, OpenAI API
    return f"AI ответил: {user_message}"

def chat(bot_router: APIRouter, templates):
    # Эндпоинт для обработки POST-запросов
    @bot_router.post("/chat")
    async def chat_post(request: Request):
        data = await request.json()
        user_message = data.get("message")  # Сохраняем сообщение пользователя в переменную
        if not user_message:
            return {"error": "Сообщение не предоставлено"}
        
        response_ai = get_ai_response(user_message)  # Получаем ответ от чат-бота
        return {"response": response_ai}  # Возвращаем ответ клиенту

    # Эндпоинт для обработки GET-запросов
    @bot_router.get("/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("index.html", {"request": request})
