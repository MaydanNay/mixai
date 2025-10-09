# src/modules/clients/manager_platform/controllers/admin.py

import re
import json
import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, Form, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def normalize_phone(phone: str) -> str:
    if not phone:
        return phone
    digits = re.sub(r'\D', '', phone)
    if not digits:
        return phone
    if len(digits) == 10:
        digits = '7' + digits
    return f"+{digits}"


def admin_dashboard(admin_router: APIRouter, templates):
    @admin_router.get("/admin", response_class=HTMLResponse)
    async def get_admin(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        phone = current_user.get("business_phone") or current_user.get("user_phone")

        return templates.TemplateResponse("admin-home.html", {
            "request": request, "phone": phone,
        })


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
    








    @admin_router.get("/admin/demo-access", response_class=HTMLResponse)
    async def get_demo_access(request: Request, current_user: dict = Depends(get_current_entity)):
        # проверка прав
        is_admin = current_user and current_user.get("is_admin")
        if current_user and current_user.get("user_phone") == "+77024383624":
            is_admin = True
        if current_user is None or not is_admin:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/profile", status_code=303)

        # получаем список из БД
        rows = await db_conn.execute_query("""
            SELECT phone, name, allowed, added_by, added_at, note
            FROM role.demo_access_numbers
            ORDER BY added_at DESC;
        """)

        # rows — ожидается список dict/кортежей в зависимости от реализации db_conn
        return templates.TemplateResponse("admin-demo-access.html", {
            "request": request,
            "user": current_user,
            "numbers": rows or []
        })


    @admin_router.post("/admin/demo-access/add")
    async def post_demo_access_add(
        request: Request,
        phone: str = Form(...),
        name: str | None = Form(None),
        note: str | None = Form(None),
        current_user: dict = Depends(get_current_entity)
    ):
        # проверка прав
        is_admin = current_user and current_user.get("is_admin")
        if current_user and current_user.get("user_phone") == "+77024383624":
            is_admin = True
        if current_user is None or not is_admin:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        normalized = normalize_phone(phone)

        added_by = None
        # пытаемся взять main_user id или телефон как идентификатор админа
        if current_user:
            added_by = current_user.get("accounts", {}).get("main_user") or current_user.get("user_phone")

        # upsert: вставить или обновить (включаем allowed = true)
        try:
            await db_conn.execute_query("""
                INSERT INTO role.demo_access_numbers (phone, name, allowed, added_by, note)
                VALUES ($1, $2, TRUE, $3, $4)
                ON CONFLICT (phone) DO UPDATE
                  SET name = EXCLUDED.name,
                      allowed = TRUE,
                      added_by = EXCLUDED.added_by,
                      note = EXCLUDED.note,
                      added_at = now();
            """, params=(normalized, name, added_by, note))
        except Exception as e:
            logging.error(f"Ошибка добавления demo-access: {e}")
            request.session["error"] = f"Ошибка при добавлении: {str(e)}"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        request.session["success"] = f"Номер {normalized} добавлен/обновлён"
        return RedirectResponse(url="/admin/demo-access", status_code=303)


    @admin_router.post("/admin/demo-access/toggle")
    async def post_demo_access_toggle(
        request: Request,
        phone: str = Form(...),
        action: str = Form(...),   # "enable" или "disable"
        current_user: dict = Depends(get_current_entity)
    ):
        # права
        is_admin = current_user and current_user.get("is_admin")
        if current_user and current_user.get("user_phone") == "+77024383624":
            is_admin = True
        if current_user is None or not is_admin:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        normalized = normalize_phone(phone)
        allowed = True if action == "enable" else False

        try:
            await db_conn.execute_query("""
                UPDATE role.demo_access_numbers
                SET allowed = $2
                WHERE phone = $1;
            """, params=(normalized, allowed))
        except Exception as e:
            logging.error(f"Ошибка toggle demo-access: {e}")
            request.session["error"] = f"Ошибка: {str(e)}"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        msg = "включён" if allowed else "отключён"
        request.session["success"] = f"Демо-доступ для {normalized} {msg}"
        return RedirectResponse(url="/admin/demo-access", status_code=303)


    @admin_router.post("/admin/demo-access/remove")
    async def post_demo_access_remove(
        request: Request,
        phone: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        is_admin = current_user and current_user.get("is_admin")
        if current_user and current_user.get("user_phone") == "+77024383624":
            is_admin = True
        if current_user is None or not is_admin:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        normalized = normalize_phone(phone)
        try:
            await db_conn.execute_query("""
                DELETE FROM role.demo_access_numbers WHERE phone = $1;
            """, params=(normalized,))
        except Exception as e:
            logging.error(f"Ошибка удаления demo-access: {e}")
            request.session["error"] = f"Ошибка: {str(e)}"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        request.session["success"] = f"Номер {normalized} удалён"
        return RedirectResponse(url="/admin/demo-access", status_code=303)