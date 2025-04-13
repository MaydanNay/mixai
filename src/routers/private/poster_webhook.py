import hashlib
import logging
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Request, HTTPException

# Секретный ключ вашего приложения
CLIENT_SECRET = '5284de7de5d1fa570bf15bc5d5101b5d'

def verify_webhook(data: dict, client_secret: str) -> bool:
    """
    Функция проверяет подпись входящего вебхука.
    Алгоритм:
    1. Извлекаем значение параметра 'verify' и удаляем его из данных.
    2. Формируем список из значений: account, object, object_id, action.
    3. Если присутствует параметр 'data', добавляем его.
    4. Добавляем время (time) и секретный ключ.
    5. Склеиваем все значения через ';' и вычисляем MD5-хэш.
    6. Сравниваем полученный хэш с оригинальным значением.
    """
    verify_original = data.get("verify")
    if not verify_original:
        return False

    # Создаем список параметров для проверки
    parts = [
        str(data.get("account", "")),
        str(data.get("object", "")),
        str(data.get("object_id", "")),
        str(data.get("action", ""))
    ]
    
    # Если присутствует дополнительный параметр 'data', добавляем его
    if "data" in data:
        parts.append(str(data["data"]))
    
    parts.append(str(data.get("time", "")))
    parts.append(client_secret)
    
    # Формируем строку для хэширования
    string_to_hash = ";".join(parts)
    calculated_hash = hashlib.md5(string_to_hash.encode("utf-8")).hexdigest()
    
    return calculated_hash == verify_original

def poster_webhook(private_router: APIRouter):
    @private_router.post("/poster/webhook")
    async def webhook_handler(request: Request):
        try:
            payload = await request.json()
        except Exception as e:
            raise HTTPException(status_code=400, detail="Неверный формат данных")

        if not verify_webhook(payload, CLIENT_SECRET):
            raise HTTPException(status_code=400, detail="Verification failed")

        # Здесь можно добавить дополнительную обработку данных вебхука
        logging.info("Получен валидный вебхук:", payload)

        # Ответ обязательно должен возвращать HTTP 200, чтобы Poster не пытался отправлять вебхук повторно.
        return JSONResponse(content={"status": "accept"})
