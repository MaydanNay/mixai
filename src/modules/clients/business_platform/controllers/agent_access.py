import re
import json
import uuid
import logging
import datetime
from uuid import UUID
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Form, Path, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.business_platform.controllers.agent_knowledge import serialize_record

class ShopAccess(BaseModel):
    access: bool


def agent_access(agent_router: APIRouter, templates: Jinja2Templates):
    @agent_router.get("/business/agent/access", response_class=HTMLResponse)
    async def get_agent_access(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-access.html", 
            {"request": request, "agent_id": current_user.get("agent_id")}
        )


    @agent_router.get("/business/agent/{agent_id}/shop-access")
    async def get_shop_access(
        request: Request,
        agent_id: str = Path(...), 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = str(agent_id)

        # Извлекает статус доступа из БД
        row = await db_conn.execute_query("""
            SELECT is_access_get_shop
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,), fetch=True)
        if not row:
            return JSONResponse({"access": False})
        
        return JSONResponse({"access": bool(row[0].get("is_access_get_shop"))})


    @agent_router.put("/business/agent/{agent_id}/shop-access")
    async def set_shop_access(
        request: Request,
        agent_id: str = Path(...), 
        payload: ShopAccess = ..., 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = str(agent_id)

        # Обновляем статус доступа в БД
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
                SET is_access_get_shop = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id), fetch=True)
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        
        return JSONResponse(content={"access": payload.access})


    @agent_router.get("/business/agent/{agent_id}/calendar-access")
    async def get_shop_access(
        request: Request,
        agent_id: str = Path(...), 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = str(agent_id)

        # Извлекает статус доступа из БД
        row = await db_conn.execute_query("""
            SELECT is_access_get_calendar
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,), fetch=True)
        if not row:
            return JSONResponse({"access": False})
        
        return JSONResponse({"access": bool(row[0].get("is_access_get_calendar"))})


    @agent_router.put("/business/agent/{agent_id}/calendar-access")
    async def set_shop_access(
        request: Request,
        agent_id: str = Path(...), 
        payload: ShopAccess = ..., 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = str(agent_id)

        # Обновляем статус доступа в БД
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
                SET is_access_get_calendar = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id), fetch=True)
        if not result:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        return JSONResponse(content={"access": payload.access})