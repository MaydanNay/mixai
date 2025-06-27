import logging
import httpx
from fastapi import APIRouter, HTTPException, Form, Request, Cookie, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse


def auth_pasiflora(auth_router: APIRouter, templates: Jinja2Templates):
    @auth_router.get(
        "/auth/pasiflora",
        response_class=HTMLResponse,
        summary="Форма ввода учетных данных Pasiflora"
    )
    async def get_pasiflora_form(request: Request):
        return templates.TemplateResponse(
            "pasiflora_form.html",
            {"request": request}
        )

    @auth_router.post("/auth/pasiflora/start", response_class=HTMLResponse)
    async def start_pasiflora_integration(
        request: Request,
        business_id: str = Cookie(None),
        crm_username: str = Form(...),
        crm_password: str = Form(...)
    ):
        if not business_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="business_id не найден в cookies"
            )

        # Адаптировать
        agent_id = "676f0fb65532f652c20a8d8a"

        # Вызов внутреннего роутера /crm/run
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    "https://mxr.kz/crm/run",
                    json={
                        "agent_id": agent_id,
                        "crm": "pasiflora",
                        "crm_username": crm_username,
                        "crm_password": crm_password
                    }, timeout=10.0
                )
        except httpx.RequestError as e:
            logging.error(f"Ошибка подключения к CRM‑сервису: {e}")
            return templates.TemplateResponse(
                "pasiflora_form.html",
                {
                    "request": request,
                    "error": "Не удалось подключиться к сервису интеграции. Попробуйте позже."
                },
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        # Разбираем тело ответа единожды
        content_type = resp.headers.get("content-type", "")
        if content_type.startswith("application/json"):
            try:
                data = resp.json()
            except ValueError:
                logging.error(f"Не удалось распарсить JSON из ответа: {resp.text}")
                data = {"detail": resp.text}
        else:
            logging.debug(f"Ожидали JSON, но получили Content-Type: {content_type}")
            data = {"detail": resp.text}

        # 401 Unauthorized — неверные учётные данные
        if resp.status_code == status.HTTP_401_UNAUTHORIZED:
            detail = data.get("detail", "Неверный логин или пароль")
            logging.warning(f"Аутентификация Pasiflora не пройдена: {detail}")
            return templates.TemplateResponse(
                "pasiflora_form.html",
                {"request": request, "error": detail},
                status_code=status.HTTP_401_UNAUTHORIZED
            )

        # Любая другая ошибка
        if resp.status_code != status.HTTP_200_OK:
            detail = data.get("detail", "Ошибка интеграции")
            logging.error("Ошибка интеграции Pasiflora: %s", detail)
            return templates.TemplateResponse(
                "pasiflora_form.html",
                {"request": request, "error": detail},
                status_code=resp.status_code
            )

        # Успешная авторизация Pasiflora
        result = data.get("result")
        logging.info(f"Интеграция Pasiflora прошла успешно: {result}")
        return RedirectResponse(url="/business/connect-crm", status_code=status.HTTP_303_SEE_OTHER)

