from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

def select_role(auth_router: APIRouter, templates):
    
    # GET - отображение страницы выбора роли
    @auth_router.get("/select-role", response_class=HTMLResponse)
    async def select_role(request: Request):
        return templates.TemplateResponse("select-role.html", {"request": request})

    # POST - обработка выбора роли
    @auth_router.post("/select-role")
    async def choose_role(request: Request, role: str = Form(...)):
        if role not in ("business", "manager"):
            request.session["error"] = "Некорректная роль"
            return RedirectResponse(url="/select-role", status_code=303)
        
        response = RedirectResponse(url=f"/{role}/register", status_code=303)
        response.set_cookie(key="role", value=role, httponly=True, max_age=60*60*24*30, samesite="lax")
        return response
