from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Request

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def calendar_user(calendar_router: APIRouter, templates):
    @calendar_router.get("/calendar")
    async def calendar_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        role = current_user.get("role")
        user_id = str(current_user.get("user_id"))

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("calendar.html", {"request": request, "role": role, "is_owner": is_owner})