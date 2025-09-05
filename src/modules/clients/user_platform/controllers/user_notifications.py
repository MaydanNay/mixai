from urllib.parse import quote, urlparse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, HTMLResponse

from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def is_safe_return(path: str) -> bool:
    if not path:
        return False
    try:
        p = urlparse(path)
        if p.scheme or p.netloc:
            return False
        return path.startswith('/') and '//' not in path
    except:
        return False


def user_notifications(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/notifications", response_class=HTMLResponse)
    async def notifications_entry(request: Request, current_user: dict = Depends(get_current_entity)):
        """Универсальная точка входа /notifications:
            - если бизнес-аккаунт -> редирект на /business/notifications
            - если обычный пользователь -> рендер страницы user-notifications.html
        """
        return_to = request.query_params.get('return_to')
        if not current_user:
            request.session["error"] = "Авторизуйтесь, пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Определяем роль
        is_business = current_user.get("role") == "business"
        if is_business:
            if return_to and is_safe_return(return_to):
                return RedirectResponse(url=f"/business/notifications?return_to={quote(return_to)}", status_code=303)
            return RedirectResponse(url="/business/notifications", status_code=303)
        
        ctx = {"request": request, "return_to": return_to if is_safe_return(return_to) else None}
        return templates.TemplateResponse("user-notifications.html", ctx)