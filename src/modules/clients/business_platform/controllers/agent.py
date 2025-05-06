from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

# from src.database.database import get_db
# from src.modules.bots.models.business_data import BusinessDataORM

def ai_agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/agent", response_class=HTMLResponse)
    async def ai_agent(request: Request):
        return templates.TemplateResponse("/agent.html", {"request": request})
    
    @business_router.get("/agent/data", response_class=HTMLResponse)
    async def form_4(request: Request, templates: Jinja2Templates):
        return templates.TemplateResponse("/agent-data.html", {"request": request})

    @business_router.post("/agent/data")
    async def form_4_post(
        request: Request,
        biz_id: int = Form(...),
        bot_name: str = Form(...),
        bot_style: str = Form(...),
    ):
        # Сохраняем настройки бота
        bot_name = bot_name
        bot_style = bot_style

        return RedirectResponse("/agent", status_code=303)