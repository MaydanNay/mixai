from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Request

from src.modules.auth.auth_manager.utils.manager_verification import get_current_manager

def calendar_manager(calendar_router: APIRouter, templates):
    @calendar_router.get("/manager/calendar")
    async def calendar_get(request: Request, current_user: dict = Depends(get_current_manager)):
        if current_user is None:
            return RedirectResponse(url="/manager/login", status_code=303)

        role = current_user.get("role")
        manager_id = str(current_user.get("manager_id"))

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("calendar.html", {"request": request, "role": role, "is_owner": is_owner})