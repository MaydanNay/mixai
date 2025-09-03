import json
import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, HTTPException, Request, Body

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def bussiness_notifications(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/notifications", response_class=HTMLResponse)
    async def bussiness_notifications(request: Request, current_user: dict = Depends(get_current_entity)):
        """Обработчик для страницы уведомлений бизнеса.
        Отображает шаблон bussiness-notifications.html
        """
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
    
        return templates.TemplateResponse("/business-notifications.html", {"request": request})


    @business_router.post("/{mxr}/order")
    async def create_order(
        request: Request, 
        mxr: str, payload: dict = Body(...),
        current_user: dict = Depends(get_current_entity)
    ):
        """Ожидает JSON:
        {
            "cart": [ {name, price, image, quantity}, ... ],
            "customer_name": "...",
            "customer_phone": "...",
            "customer_comment": "..."
        }
        """
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
    
        # Валидация минимальная
        cart = payload.get("cart") or []
        if not cart:
            raise HTTPException(status_code=400, detail="Cart is empty")

        customer_name = (payload.get("customer_name") or "").strip()
        customer_phone = (payload.get("customer_phone") or "").strip()
        customer_comment = (payload.get("customer_comment") or "").strip()

        # Проверим что страница существует
        row = await db_conn.execute_query("""
            SELECT 1 FROM mxr.mixlink 
            WHERE mxr = $1
        """, (mxr,))
        if not row:
            raise HTTPException(status_code=404, detail="Page not found")

        # Сохраняем уведомление
        try:
            res = await db_conn.execute_query("""
                INSERT INTO mxr.notifications (
                    mxr, type, payload, customer_name, customer_phone, customer_comment
                ) VALUES ($1, $2, $3::jsonb, $4, $5, $6)
                RETURNING id
            """, (mxr, 'order', json.dumps({"cart": cart}), customer_name, customer_phone, customer_comment))
            inserted_id = res[0]['id'] if res else None
            return {"ok": True, "id": inserted_id}
        except Exception as e:
            logging.error(f"Error inserting order notification: {e}")
            raise HTTPException(status_code=500, detail="DB error")
