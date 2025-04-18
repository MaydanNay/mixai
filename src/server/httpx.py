import httpx
from fastapi import Request

def get_http_client(request: Request) -> httpx.AsyncClient:
    if not hasattr(request.app.state, "http_client"):
        raise RuntimeError("HTTP client not initialized")
    return request.app.state.http_client