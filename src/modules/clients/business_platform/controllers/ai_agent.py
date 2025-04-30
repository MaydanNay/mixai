from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def ai_agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/ai-agent", response_class=HTMLResponse)
    async def ai_agent(request: Request):
        return templates.TemplateResponse("/ai-agent.html", {"request": request})