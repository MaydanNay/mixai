import uuid
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

def ai_agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/agent", response_class=HTMLResponse)
    async def get_agent(request: Request):
        return templates.TemplateResponse("/agent.html", {"request": request})
    
    @business_router.get("/agent/create", response_class=HTMLResponse)
    async def get_create_agent(request: Request):
        return templates.TemplateResponse("/agent-create.html", {"request": request})

    @business_router.post("/agent/create")
    async def post_create_agent(
        bot_name: str = Form(...),
        bot_style: str = Form(...),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        bot_id = str(uuid.uuid4())
        business_id = str(current_user.get("business_id"))
        
        # Вставляем строку
        await db_conn.execute_query(f"""
                INSERT INTO bots.bots (business_id, bot_id, assistant_name, assistant_style)
                VALUES ($1, $2, $3, $4)
            """,
            params=(business_id, bot_id, bot_name, bot_style),
            fetch=False
        )
        return RedirectResponse("/agent", status_code=303)