import os
import logging
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.bot.services.openai_synchronizer import OpenAIConnector

connector = OpenAIConnector(
    assistant_id=None,
    instructions="Ваши инструкции для ассистента",
    tools=[{"type": "file_search"}]
)

def update_assistant(bot_routes: APIRouter, templates: Jinja2Templates):
    @bot_routes.get("/update-assistant", response_class=HTMLResponse)
    async def get_form(request: Request):
        return templates.TemplateResponse("form.html", {"request": request})