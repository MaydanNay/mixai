import json
import logging
from urllib.parse import quote, urlparse
from fastapi.encoders import jsonable_encoder
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Request, Body, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def is_safe_return(path: str) -> bool:
    if not path:
        return False
    try:
        p = urlparse(path)
        if p.scheme or p.netloc:
            return False
        return path.startswith('/') and '//' not in path
    except:
        return False
    
def bussiness_notifications(notifications_router: APIRouter, templates: Jinja2Templates):
    @notifications_router.get("/business/notifications", response_class=HTMLResponse)
    async def page(request: Request, current_user: dict = Depends(get_current_entity)):
        return_to = request.query_params.get('return_to')
        if not current_user or not current_user.get("mxr"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        ctx = {"request": request, "return_to": return_to if is_safe_return(return_to) else None}
        return templates.TemplateResponse("business-notifications.html", ctx)


    @notifications_router.get("/business/notifications/list")
    async def list_notifications(request: Request, current_user: dict = Depends(get_current_entity)):
        """Возвращает JSON список уведомлений для текущего бизнеса (mxr)."""
        if not current_user or not current_user.get("mxr"):
            raise HTTPException(status_code=403, detail="Not authorized")
        page_mxr = current_user.get("mxr")
        try:
            rows = await db_conn.execute_query("""
                SELECT id, type, payload, customer_name, customer_phone, customer_comment, created_at, is_read
                FROM mxr.notifications
                WHERE mxr = $1
                ORDER BY created_at DESC
                LIMIT 200
            """, (page_mxr,))

            out = []
            for r in rows:
                row = dict(r) if not isinstance(r, dict) else r.copy()

                payload = row.get("payload")
                try:
                    if isinstance(payload, str):
                        row["payload"] = json.loads(payload)
                    else:
                        row["payload"] = payload
                except Exception:
                    row["payload"] = payload

                out.append(row)

            return JSONResponse(content=jsonable_encoder(out))
        except Exception as e:
            logging.error(f"Error fetching notifications: {e}")
            raise HTTPException(status_code=500, detail="DB error")


    @notifications_router.get("/business/notifications/all", response_class=HTMLResponse)
    async def notifications_all_page(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("mxr"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        return templates.TemplateResponse("business-notifications-all.html", {"request": request})
    

    @notifications_router.post("/business/notifications/mark_read")
    async def mark_read(body: dict = Body(...), request: Request = None, current_user: dict = Depends(get_current_entity)):
        """Body: { "id": 123 } или { "ids": [1,2,3] }"""
        if not current_user or not current_user.get("mxr"):
            raise HTTPException(status_code=403, detail="Not authorized")
        
        page_mxr = current_user.get("mxr")
        ids = body.get("ids") or ([body.get("id")] if body.get("id") else [])
        if not ids:
            raise HTTPException(status_code=400, detail="No ids provided")
        try:
            await db_conn.execute_query("""
                UPDATE mxr.notifications
                SET is_read = TRUE
                WHERE id = ANY($1::bigint[]) AND mxr = $2
            """, (ids, page_mxr), fetch=False)
            return {"ok": True, "updated": len(ids)}
        except Exception as e:
            logging.error(f"Error marking notifications read: {e}")
            raise HTTPException(status_code=500, detail="DB error")


    @notifications_router.post("/business/notifications/delete")
    async def delete_notification(
        body: dict = Body(...),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("mxr"):
            raise HTTPException(status_code=403, detail="Not authorized")
        
        page_mxr = current_user.get("mxr")
        notif_id = body.get("id")
        if not notif_id:
            raise HTTPException(status_code=400, detail="No id provided")
        try:
            await db_conn.execute_query("""
                DELETE FROM mxr.notifications
                WHERE id = $1 AND mxr = $2
            """, (notif_id, page_mxr), fetch=False)
            return {"ok": True, "deleted": notif_id}
        except Exception as e:
            logging.error(f"Error deleting notification: {e}")
            raise HTTPException(status_code=500, detail="DB error")
