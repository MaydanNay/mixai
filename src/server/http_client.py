import logging
from typing import Any
from fastapi import Request
from httpx import AsyncClient
from httpx_retries import Retry, RetryTransport
from httpx import AsyncClient, Timeout, Limits, AsyncHTTPTransport, HTTPStatusError, RequestError
from tenacity import (
    retry,
    before_sleep_log,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

# Настраиваем таймауты
timeout = Timeout(connect=30.0, read=15.0, write=15.0, pool=15.0,)

# Настраиваем лимиты
limits = Limits(max_connections=100, max_keepalive_connections=20)

# Настраиваем транспорт с 5 повторными попытками при ConnectTimeout/ConnectError
retry_strategy = Retry(total=5, backoff_factor=1.0)
transport = RetryTransport(retry=retry_strategy, transport=AsyncHTTPTransport())

# Создаем клиента
client = AsyncClient(timeout=timeout, transport=transport, limits=limits)
logger = logging.getLogger(__name__)

@retry(
    stop=stop_after_attempt(5),                 # максимум 5 попыток
    wait=wait_exponential(multiplier=1, min=1, max=10),  # экспоненциальный бэкофф
    retry=(
        retry_if_exception_type(HTTPStatusError)
        | retry_if_exception_type(RequestError)
    ),
    before_sleep=before_sleep_log(logger, logging.WARNING)
)

def get_http_client(request: Request) -> AsyncClient:
    return request.app.state.http_client

async def fetch_with_retry(url: str, params: dict) -> dict[str, Any]:
    """Выполняет GET-запрос с повторными попытками."""
    response = await client.get(url, params=params)
    response.raise_for_status()
    data = response.json()
    
    # Дополнительное условие: если Graph API вернул «error» в теле
    if isinstance(data, dict) and data.get("error"):
        err = data["error"]
        raise HTTPStatusError(
            message=f"{err['code']}: {err['message']}",
            request=response.request,
            response=response
        )
    return data
