from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from fastapi import APIRouter, Request


def instagram(business_router: APIRouter, templates: Jinja2Templates):
    async def instagram():
        @business_router.get("/instagram", response_class=HTMLResponse)
        async def get_agent_skills(request: Request):
            """Управление навыками агента.
            """
            return templates.TemplateResponse("instagram.html", {"request": request})