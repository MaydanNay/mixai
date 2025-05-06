import uuid
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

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
        current_user: dict = Depends(get_current_user_optional)
    ):
        bot_id = str(uuid.uuid4())
        business_id = current_user.get("business_id")
        
        # Вставляем строку
        await db_conn.execute_query(f"""
                INSERT INTO bots.bots (bot_id, assistant_name, assistant_style)
                VALUES ($1, $2, $3)
                WHERE business_id = $4
            """,
            params=(bot_id, bot_name, bot_style, business_id),
            fetch=False
        )
        return RedirectResponse("/agent", status_code=303)