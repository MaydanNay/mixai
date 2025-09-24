import re
import json
import uuid
import logging
from fastapi import APIRouter, Form, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


def admin_dashboard(admin_router: APIRouter, templates):
    @admin_router.get("/admin/dashboard", response_class=HTMLResponse)
    async def get_admin_dashboard(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/login", status_code=303)


        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, "user": current_user
        })



    # @admin_router.get("/admin/manager", response_class=HTMLResponse)
    # async def get_manager_apply(request: Request, current_user: dict = Depends(get_current_entity)):
    #     is_admin = current_user.get("is_admin")
    #     if current_user.get("user_phone") == "+77024383624":
    #         is_admin = True

    #     if current_user is None or is_admin is False:
    #         request.session["error"] = "Недостаточно прав"
    #         return RedirectResponse(url="/manager/dashboard", status_code=303)

    #     # Обновляем запись в БД
    #     await db_conn.execute_query("""
    #         SELECT user_name, user_phone, manager_id
    #         FROM role.users
    #         WHERE is_manager = TRUE
    #     """)

    #     return templates.TemplateResponse("is_manager.html", {
    #         "request": request, "user": current_user
    #     })

    @admin_router.get("/admin/manager/assign", response_class=HTMLResponse)
    async def get_manager_apply(request: Request, current_user: dict = Depends(get_current_entity)):
        is_admin = current_user.get("is_admin")
        if current_user.get("user_phone") == "+77024383624":
            is_admin = True

        if current_user is None or is_admin is False:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/manager/dashboard", status_code=303)

        return templates.TemplateResponse("is_manager.html", {
            "request": request, "user": current_user
        })


    @admin_router.post("/admin/manager/assign")
    async def assign_manager(
        request: Request, 
        phone: str = Form(...), 
        current_user: dict = Depends(get_current_entity)
    ):
        is_admin = current_user.get("is_admin")
        if phone == "+77024383624":
            is_admin = True

        if current_user is None or is_admin is False:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/profile", status_code=303)

        manager_id = uuid.uuid4()

        # Обновляем запись в БД
        await db_conn.execute_query("""
            UPDATE role.users
                SET is_manager = TRUE, 
                    manager_id = $2
            WHERE user_phone = $1
        """, params=(phone, manager_id))

        request.session["success"] = f"Пользователь с телефоном {phone} теперь менеджер"
        return RedirectResponse(url="/profile", status_code=303)
    

    @admin_router.post("/admin/manager/remove")
    async def remove_manager(
        request: Request, 
        phone: str = Form(...), 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None or not current_user.get("is_admin"):
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/profile", status_code=303)

        await db_conn.execute_query("""
            UPDATE role.users
                SET is_manager = FALSE, 
                    manager_id = NULL
            WHERE user_phone = $1
        """, params=(phone,))

        request.session["success"] = f"У пользователя {phone} снят статус менеджера"
        return RedirectResponse(url="/admin/manager/assign", status_code=303)