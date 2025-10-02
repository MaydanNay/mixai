import re
import json
import uuid
import logging
from fastapi.encoders import jsonable_encoder
from fastapi import APIRouter, Form, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


def manager_dashboard(manager_router: APIRouter, templates):
    @manager_router.get("/manager/dashboard", response_class=HTMLResponse)
    async def get_manager_dashboard(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        if current_user.get("is_manager") is None:
            request.session["error"] = "Вы не менеджер, чтобы получить доступ к кабинету менеджера оставьте заявку в профиле."
            return RedirectResponse(url="/profile", status_code=303)
        
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))
        avatar_image = current_user.get("profile_avatar_image")

        # Получаем список бизнесов из БД
        rows = await db_conn.execute_query("""
            SELECT business_id, business_tariff 
            FROM role.businesses 
            WHERE manager_id = $1
        """, params=(manager_id,))
        
        logging.info(f"[mgr dashboard] rows: {rows!r}")

        # Количество бизнесов - это длина списка rows
        businesses_count = len(rows)

        # Взять тариф первого бизнеса
        businesses_tariff = rows[0].get("business_tariff") if rows else None

        # Пример расчёта прибыли
        businesses_profit = 0
        if businesses_tariff == 'Spark':
            businesses_profit = 35000

        # Если нужно суммировать по всем тарифам
        tariff_to_profit = {'Spark': 35000, 'Lite': 15000}
        businesses_profit = sum(tariff_to_profit.get(r.get('business_tariff'), 0) for r in rows)

        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, 
            "user": current_user, 
            "avatar_image": avatar_image, 
            "is_owner": is_owner, 
            "businesses_count": businesses_count, 
            "businesses_profit": businesses_profit
        })
    
    
    @manager_router.get("/manager/businesses", response_class=HTMLResponse)
    async def get_manager_businesses(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        if current_user.get("is_manager") is None:
            request.session["error"] = "Вы не менеджер, чтобы получить доступ к кабинету менеджера оставьте заявку в профиле."
            return RedirectResponse(url="/profile", status_code=303)
        
        manager_id = str(current_user.get("manager_id"))
        is_owner = bool(current_user.get("mxr"))
        
        # Получаем JSON-массив бизнесов из БД
        rows = await db_conn.execute_query("""
            SELECT * FROM role.businesses 
            WHERE manager_id = $1
        """, params=(manager_id,))

        records = rows or []

        # Логируем структуру на всякий случай
        logging.info(f"[get_manager_businesses] rows type: {type(records)}, len: {len(records)}")
        if len(records) > 0:
            logging.info(f"[get_manager_businesses] first row: {records[0]!r}")

        # Преобразуем каждый элемент в объект для шаблона
        businesses = []
        for b in records:
            businesses.append({
                "business_id": b.get("business_id"),
                "business_name": b.get("business_name"),
                "business_niche": b.get("business_niche"),
                "business_phone": b.get("business_phone"),
                "business_email": b.get("business_email"),
                "business_city": b.get("business_city"),
                "business_owner_name": b.get("business_owner_name"),
                "business_avatar": b.get("business_profile_avatar_image"),
                "business_cover": b.get("business_profile_cover_image"),
            })

        # Вычислить businesses_profit
        businesses_profit = 0
        if records:
            first_tariff = records[0].get("business_tariff")
            if first_tariff == "Spark":
                businesses_profit = 35000
            elif first_tariff == "Lite":
                businesses_profit = 15000
            
        return templates.TemplateResponse("manager-businesses.html", {
            "request": request, 
            "businesses": businesses, 
            "user": current_user, 
            "is_owner": is_owner,  
            "businesses_profit": businesses_profit
        })
    


    @manager_router.get("/manager/apply", response_class=HTMLResponse)
    async def get_manager_apply(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Пожалуйста, авторизуйтесь."
            return RedirectResponse(url="/login", status_code=303)

        if current_user.get("is_manager"):
            request.session["error"] = "Вы уже являетесь менеджером."
            return RedirectResponse(url="/manager/dashboard", status_code=303)

        return templates.TemplateResponse("manager-application.html", {
            "request": request, "user": current_user
        })


    @manager_router.post("/manager/apply")
    async def post_manager_apply(
        request: Request,
        full_name: str = Form(...),
        phone: str = Form(...),
        email: str = Form(None),
        bank_name: str = Form(...),
        bank_bik: str = Form(...),
        bank_number: str = Form(...),
        comment: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Пожалуйста, авторизуйтесь."
            return RedirectResponse(url="/login", status_code=303)

        if current_user.get("is_manager"):
            request.session["error"] = "Вы уже менеджер."
            return RedirectResponse(url="/manager/dashboard", status_code=303)

        if not re.match(r"^\+\d{11}$", phone):
            request.session["error"] = "Неверный формат телефона"
            return RedirectResponse(url="/manager/apply", status_code=303)

        rows = await db_conn.execute_query("""
            SELECT 1 FROM role.manager_applications 
            WHERE user_id = $1 AND status = 'pending'
        """, params=(str(current_user["user_id"]),))
        if rows:
            request.session["error"] = "У вас уже есть незавершённая заявка"
            return RedirectResponse(url="/manager/apply", status_code=303)

        try:
            await db_conn.execute_query("""
                INSERT INTO role.manager_applications (
                    user_id, full_name, user_phone, email, comment, status, created_at
                ) VALUES ($1, $2, $3, $4, $5, 'pending', NOW())
            """, params=(str(current_user["user_id"]), full_name, phone, email, comment))
        except Exception as e:
            logging.error(f"Ошибка сохранения заявки: {e}")
            request.session["error"] = "Не удалось отправить заявку, попробуйте позже"
            return RedirectResponse(url="/manager/apply", status_code=303)
        
        request.session["success"] = "Заявка отправлена! Мы свяжемся с вами."
        return RedirectResponse(url="/profile", status_code=303)







    @manager_router.get("/admin/manager/assign", response_class=HTMLResponse)
    async def get_manager_apply(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None or current_user.get("is_admin") is False:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/manager/dashboard", status_code=303)

        return templates.TemplateResponse("is_manager.html", {
            "request": request, "user": current_user
        })

    @manager_router.post("/admin/manager/assign")
    async def assign_manager(
        request: Request, 
        phone: str = Form(...), 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None or current_user.get("is_admin") is False:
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
    
    @manager_router.post("/admin/manager/remove")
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
    


    @manager_router.get("/manager/businesses/{business_id}/json")
    async def get_manager_business_json(
        business_id: str,
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None or not current_user.get("is_manager"):
            raise HTTPException(status_code=403, detail="Нет доступа")

        manager_id = str(current_user.get("manager_id"))

        rows = await db_conn.execute_query("""
            SELECT * FROM role.businesses
            WHERE manager_id = $1 
                AND business_id = $2
            LIMIT 1
        """, params=(manager_id, business_id))
        if not rows:
            return JSONResponse({"detail": "not found"}, status_code=404)

        b = rows[0]

        payload = {
            "business_id": b.get("business_id"),
            "business_name": b.get("business_name") or "",
            "business_niche": b.get("business_niche") or "",
            "business_phone": b.get("business_phone") or "",
            "business_email": b.get("business_email") or "",
            "business_city": b.get("business_city") or "",
            "business_owner_name": b.get("business_owner_name") or "",
            "business_avatar": b.get("business_profile_avatar_image") or "/chat/images/defaultavatar.png",
            "business_cover": b.get("business_profile_cover_image") or "",
            "business_tariff": b.get("business_tariff") or "",
        }

        return JSONResponse(content=jsonable_encoder(payload))
    











    def normalize_phone(phone: str) -> str:
        if not phone:
            return phone
        digits = re.sub(r'\D', '', phone)
        if not digits:
            return phone
        if len(digits) == 10:
            digits = '7' + digits
        return f"+{digits}"


    @manager_router.get("/admin", response_class=HTMLResponse)
    async def get_admin(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        phone = current_user.get("business_phone") or current_user.get("user_phone")

        return templates.TemplateResponse("admin-home.html", {
            "request": request, "phone": phone,
        })


    @manager_router.get("/admin/dashboard", response_class=HTMLResponse)
    async def get_admin_dashboard(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/login", status_code=303)


        return templates.TemplateResponse("manager-dashboard.html", {
            "request": request, "user": current_user
        })


    @manager_router.get("/admin/demo-access", response_class=HTMLResponse)
    async def get_demo_access(request: Request, current_user: dict = Depends(get_current_entity)):
        # проверка прав
        is_admin = False
        user_phone = current_user.get("user_phone") or current_user.get("business_phone")
        if current_user and user_phone == "+77024383624":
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


    @manager_router.post("/admin/demo-access/add")
    async def post_demo_access_add(
        request: Request,
        phone: str = Form(...),
        name: str | None = Form(None),
        note: str | None = Form(None),
        current_user: dict = Depends(get_current_entity)
    ):
        # проверка прав
        is_admin = current_user and current_user.get("is_admin")
        user_phone = current_user.get("user_phone") or current_user.get("business_phone")
        if current_user and user_phone == "+77024383624":
            is_admin = True
        if current_user is None or not is_admin:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        normalized = normalize_phone(phone)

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
            """, params=(normalized, name, None, note))
        except Exception as e:
            logging.error(f"Ошибка добавления demo-access: {e}")
            request.session["error"] = f"Ошибка при добавлении: {str(e)}"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        request.session["success"] = f"Номер {normalized} добавлен/обновлён"
        return RedirectResponse(url="/admin/demo-access", status_code=303)


    @manager_router.post("/admin/demo-access/toggle")
    async def post_demo_access_toggle(
        request: Request,
        phone: str = Form(...),
        action: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        # права
        is_admin = current_user and current_user.get("is_admin")
        user_phone = current_user.get("user_phone") or current_user.get("business_phone")
        if current_user and user_phone == "+77024383624":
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


    @manager_router.post("/admin/demo-access/remove")
    async def post_demo_access_remove(
        request: Request,
        phone: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        is_admin = False
        user_phone = current_user.get("user_phone") or current_user.get("business_phone")
        if current_user and user_phone == "+77024383624":
            is_admin = True

        if current_user is None or not is_admin:
            request.session["error"] = "Недостаточно прав"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        normalized = normalize_phone(phone)
        try:
            await db_conn.execute_query("""
                DELETE FROM role.demo_access_numbers 
                WHERE phone = $1;
            """, params=(normalized,))
        except Exception as e:
            logging.error(f"Ошибка удаления demo-access: {e}")
            request.session["error"] = f"Ошибка: {str(e)}"
            return RedirectResponse(url="/admin/demo-access", status_code=303)

        request.session["success"] = f"Номер {normalized} удалён"
        return RedirectResponse(url="/admin/demo-access", status_code=303)