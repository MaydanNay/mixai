from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn

def ai_agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/agent", response_class=HTMLResponse)
    async def ai_agent(request: Request):
        return templates.TemplateResponse("/agent.html", {"request": request})
    
    @business_router.get("/agent/data", response_class=HTMLResponse)
    async def get_agent_data(request: Request):
        return templates.TemplateResponse("/agent-data.html", {"request": request})

    @business_router.post("/agent/data")
    async def post_agent_data(
        bot_name: str = Form(...),
        bot_style: str = Form(...),
    ):
        # Вставляем строку
        await db_conn.execute_query(f"""
                INSERT INTO bots.bots (assistant_name, assistant_style)
                VALUES ($1, $2)
            """,
            params=(bot_name, bot_style),
            fetch=False
        )
        return RedirectResponse("/agent", status_code=303)