from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Request

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


def calendar_business(calendar_router: APIRouter, templates):
    @calendar_router.get("/business/calendar")
    async def get_calendar(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        role = current_user.get("role")
        business_id = str(current_user.get("business_id"))
        agent_id = current_user.get("agent_id")

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("calendar.html", {
            "request": request, "role": role, "agent_id": agent_id, "is_owner": is_owner
        })