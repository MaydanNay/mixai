import time
from collections import defaultdict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

# Настройки лимита: 100 запросов за 60 секунд
RATE_LIMIT = 1000
WINDOW_SIZE = 30
ip_requests = defaultdict(list)

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host
        now = time.time()
        ip_requests[client_ip] = [t for t in ip_requests[client_ip] if now - t < WINDOW_SIZE]
        if len(ip_requests[client_ip]) >= RATE_LIMIT:
            return Response("Слишком много запросов", status_code=429)
        ip_requests[client_ip].append(now)
        return await call_next(request)
