import json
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

        if current_user.get("role") != "manager":
            logging.info("Доступ в личный кабинет менеджера доступен только manager")
            return RedirectResponse(url="/manager/login", status_code=303)
        
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))
        avatar_image = current_user.get("manager_profile_avatar_image")

        rows = await db_conn.execute_query("""
            SELECT businesses FROM role.managers WHERE manager_id = $1
        """, params=(manager_id,))
        row = rows[0] if rows else None
        raw = row["businesses"] if row else []

        # если БД отдала строку — распарсим её, иначе оставим как есть
        if isinstance(raw, str):
            try:
                businesses_list = json.loads(raw)
            except json.JSONDecodeError:
                logging.error("Не удалось распознать JSON в поле businesses")
                businesses_list = []
        else:
            businesses_list = raw

        logging.info(f"=== {businesses_list} ===")
        businesses_count = len(businesses_list)

        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, "user": current_user, "avatar_image": avatar_image, 
            "is_owner": is_owner, "businesses_count": businesses_count
        })
    
    @manager_router.get("/manager/businesses", response_class=HTMLResponse)
    async def get_manager_businesses(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)
        
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))
        
        rows = await db_conn.execute_query("""
            SELECT businesses FROM role.managers WHERE manager_id = $1
        """, params=(manager_id,))
        row = rows[0] if rows else None

        business = []
        # businesses_list = row["businesses"] if row else []
        # if businesses_list:
        #     for b in businesses_list:
        #         business.append({
        #             "business_id": b.get("business_id"),
        #             "business_name": b.get("business_name"),
        #             "business_phone": b.get("business_phone"),
        #         })

        return templates.TemplateResponse("manager-businesses.html", {
            "request": request, "businesses": business, "user": current_user, "is_owner": is_owner
        })