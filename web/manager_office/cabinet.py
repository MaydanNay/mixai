from fastapi import Request
from fastapi.responses import HTMLResponse

async def cabinet(auth_router, templates):
    @auth_router.get("/", response_class=HTMLResponse)
    async def cabinet(request: Request):
        return templates.TemplateResponse("cabinet.html", {
            "request": request,
        })
