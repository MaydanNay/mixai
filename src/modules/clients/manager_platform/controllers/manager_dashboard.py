import logging
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


def manager_dashboard(manager_router: APIRouter, templates):
    @manager_router.get("/manager/dashboard", response_class=HTMLResponse)
    async def get_manager_dashboard(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)

        role = current_user.get("role")
        if role != "manager":
            logging.info(f"Доступ в личный кабинет менеджера доступен только manager")
            return RedirectResponse(url="/manager/login", status_code=303)
        
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))
        avatar_image = current_user.get("manager_profile_avatar_image")

        row = await db_conn.execute_query("""
            SELECT jsonb_array_length(businesses) AS cnt
            FROM role.managers
            WHERE manager_id = $1
        """, params=(manager_id,))
        businesses_count = row and row["cnt"] or 0

        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, "user": current_user, "avatar_image": avatar_image, "is_owner": is_owner, "businesses_count": businesses_count
        })
    
    @manager_router.get("/manager/businesses", response_class=HTMLResponse)
    async def get_manager_businesses(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)
        
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))
        
        row = await db_conn.execute_query("""
            SELECT businesses FROM role.managers WHERE manager_id = $1
        """, params=(manager_id,))

        business = []
        businesses = row and row["businesses"] or []
        for b in businesses:
            business.append({
                "business_id": b.get("business_id"),
                "business_name": b.get("business_name"),
                "business_phone":b.get("business_phone"),
            })

        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, "businesses": business, "user": current_user, "is_owner": is_owner
        })