import logging
from fastapi import Request, Response

logger = logging.getLogger("uvicorn.error")

async def handle_exceptions(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        logger.exception(f"Ошибка при обработке запроса {request.url}: {exc}")
        return Response("Внутренняя ошибка сервера", status_code=500)
