from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Request

from src.modules.auth.auth_users.utils.auth_verification import get_current_user

def calendar(calendar_router: APIRouter, templates):
    @calendar_router.get("/calendar")
    async def calendar_get(request: Request, current_user: dict = Depends(get_current_user)):
        if current_user is None:
            return RedirectResponse(url=f"/business/login", status_code=303)

        role = current_user.get("role")
        user_id = str(current_user.get("user_id"))
        agent_id = current_user.get("agent_id")

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("calendar.html", {
            "request": request, "role": role, "agent_id": agent_id, "is_owner": is_owner
        })