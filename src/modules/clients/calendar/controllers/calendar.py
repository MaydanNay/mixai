from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def calendar(calendar_router: APIRouter, templates):
    @calendar_router.get("/calendar")
    async def calendar(request: Request, role: str | None = Cookie(None), current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            login_map = {"business": "/business/login", "manager": "/manager/login", "user": "/login"}
            login_url = login_map.get(role or "", "/login")
            request.session["error"] = {
                "/business/login": "Авторизуйтесь как бизнес пожалуйста", "/manager/login": "Авторизуйтесь как менеджер пожалуйста", "/login": "Авторизуйтесь пожалуйста"
            }[login_url]

            return RedirectResponse(url=login_url, status_code=303)

        is_owner = bool(current_user.get("mxr"))

        # Формируем контекст для шаблона
        context = {"request": request, "role": role, "is_owner": is_owner,}

        # Добавляем специфичные для роли поля в контекст
        if role == "business":
            context["entity_id"] = str(current_user.get("business_id"))
            context["agent_id"]  = current_user.get("agent_id")
        elif role == "manager":
            context["entity_id"] = str(current_user.get("manager_id"))
        else:
            context["entity_id"] = str(current_user.get("user_id"))

        # Рендерим единый шаблон
        return templates.TemplateResponse("calendar.html", context)
