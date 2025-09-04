# business_orders.py
import json
import logging
from fastapi.encoders import jsonable_encoder
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Body, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def business_orders_router(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/orders", response_class=HTMLResponse)
    async def page(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("mxr"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        return templates.TemplateResponse("business-order.html", {"request": request})


    @business_router.get("/business/orders/list")
    async def orders_list(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("mxr"):
            raise HTTPException(status_code=403, detail="Not authorized")
        page_mxr = current_user.get("mxr")
        try:
            rows = await db_conn.execute_query("""
                SELECT id, payload, customer_name, customer_phone, total, status, created_at
                FROM mxr.orders
                WHERE mxr = $1
                ORDER BY 
                    created_at DESC
                LIMIT 500
            """, (page_mxr,))

            out = []
            for r in rows:
                row = dict(r) if not isinstance(r, dict) else r.copy()
                payload = row.get("payload") or {}
                if isinstance(payload, str):
                    try:
                        payload = json.loads(payload)
                    except:
                        payload = {}

                first = (payload.get("cart") or [None])[0] if payload else None
                thumbnail = first.get("image") if first else None
                first_name = first.get("name") if first else None
                items_count = sum([int(i.get("quantity") or 0) for i in (payload.get("cart") or [])])
                out.append({
                    "id": row.get("id"),
                    "created_at": row.get("created_at"),
                    "status": row.get("status"),
                    "customer_name": row.get("customer_name"),
                    "customer_phone": row.get("customer_phone"),
                    "total": float(row.get("total") or 0),
                    "thumbnail": thumbnail,
                    "first_item_name": first_name,
                    "items_count": items_count
                })
            return JSONResponse(content=jsonable_encoder(out))
        except Exception as e:
            logging.error(f"Error fetching orders: {e}")
            raise HTTPException(status_code=500, detail="DB error")


    @business_router.get("/business/orders/{order_id}")
    async def order_detail(order_id: int, request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("mxr"):
            raise HTTPException(status_code=403, detail="Not authorized")
        
        page_mxr = current_user.get("mxr")

        try:
            rows = await db_conn.execute_query("""
                SELECT id, payload, customer_name, customer_phone, customer_comment, total, status, created_at
                FROM mxr.orders
                WHERE mxr = $1 AND id = $2
            """, (page_mxr, order_id))
            if not rows:
                raise HTTPException(status_code=404, detail="Order not found")
            
            row = dict(rows[0]) if not isinstance(rows[0], dict) else rows[0].copy()
            payload = row.get("payload")

            try:
                if isinstance(payload, str):
                    payload = json.loads(payload)
            except:
                payload = payload
            row["payload"] = payload

            return JSONResponse(content=jsonable_encoder(row))
        except HTTPException:
            raise
        except Exception as e:
            logging.error(f"Error fetching order detail: {e}")
            raise HTTPException(status_code=500, detail="DB error")


    @business_router.post("/business/orders/{order_id}/status")
    async def update_status(
        order_id: int, 
        body: dict = Body(...), 
        request: Request = None, 
        current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("mxr"):
            raise HTTPException(status_code=403, detail="Not authorized")
        
        new_status = (body.get("status") or "").strip()
        if new_status not in ("new","processing","sent","cancelled","done"):
            raise HTTPException(status_code=400, detail="Invalid status")
        
        page_mxr = current_user.get("mxr")

        try:
            res = await db_conn.execute_query("""
                UPDATE mxr.orders
                SET status = $1, updated_at = now()
                WHERE id = $2 AND mxr = $3
                RETURNING id
            """, (new_status, order_id, page_mxr))

            if not res:
                raise HTTPException(status_code=404, detail="Order not found")
            return {"ok": True, "status": new_status}
        except Exception as e:
            logging.error(f"Error updating order status: {e}")
            raise HTTPException(status_code=500, detail="DB error")
