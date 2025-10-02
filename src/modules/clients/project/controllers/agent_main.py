# src/modules/clients/project/controllers/agent_main.py

import json
import logging
import uuid
from uuid import uuid4, UUID
from fastapi import Body, Cookie, status
from datetime import datetime, timezone
from fastapi.encoders import jsonable_encoder
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import WSCONN_AGENT
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity, get_optional_entity
from src.database.db_queries_history import _normalize_to_role_content, delete_bot_customer_history, get_bot_customer_messages

async def authorization_check(request: Request, role: str, current_user: dict):
    if current_user is None:
        login_map = {
            "user": "/login",
            "business": "/business/login", 
        }
        login_url = login_map.get(role or "", "/login")
        request.session["error"] = {
            "/login": "Авторизуйтесь пожалуйста",
            "/business/login": "Авторизуйтесь как бизнес-аккаунт пожалуйста", 
        }[login_url]
        return RedirectResponse(url=login_url, status_code=303)
    


def agent_main(project_router: APIRouter, templates: Jinja2Templates):
    @project_router.get("/workspace", response_class=HTMLResponse)
    async def get_agent_tariff(
        request: Request, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        """Рабочее пространство агента"""
        logging.info(f"role {role}")
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))

        agent_id = str(current_user.get("agent_id"))
        agent_name = current_user.get("agent_name")

        return templates.TemplateResponse("agent-workspace.html", {
            "request": request, "business_id": user_id, "agent_id": agent_id
        })
        

    @project_router.get("/project/info/{project_id}")
    async def project_info(
        request: Request, 
        project_id: str | UUID,
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))

        # Извлекаем из БД
        rows = await db_conn.execute_query('''
            SELECT project_id, project_name, agent_id, thread_id, meta
            FROM bots.projects
            WHERE business_id = $1 AND project_id = $2
            LIMIT 1
        ''', params=(user_id, str(project_id)), fetch=True)
        if not rows:
            return JSONResponse({}, status_code=404)
        
        meta = rows[0].get("meta") or {}
        if isinstance(meta, str):
            try: 
                meta = json.loads(meta)
            except: 
                meta = {}

        emoji = meta.get("emoji") or "📝"
        tools = meta.get("tools", [])

        return JSONResponse({
            "project_id": str(rows[0].get("project_id")),
            "project_name": rows[0].get("project_name"),
            "agent_id": str(rows[0].get("agent_id")) if rows[0].get("agent_id") else None,
            "thread_id": str(rows[0].get("thread_id")) if rows[0].get("thread_id") else None,
            "tools": tools,
            "emoji": emoji
        })


    @project_router.post("/project/{project_id}/tools")
    async def update_project_tools(
        request: Request,
        project_id: str, 
        payload: dict = Body(...), 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))

        tools = payload.get("tools") or []
        try:
            await db_conn.execute_query('''
                UPDATE bots.projects
                    SET meta = jsonb_set(COALESCE(meta, '{}'::jsonb), '{tools}', $1::jsonb, true),
                        updated_at = now()
                WHERE business_id = $2 AND project_id = $3
            ''', params=(json.dumps(tools, ensure_ascii=False), user_id, str(project_id)))
        except Exception as e:
            logging.exception("update_project_tools failed: %s", e)
            return JSONResponse({"error":"db_error"}, status_code=500)
        return JSONResponse({"ok": True, "tools": tools})


    @project_router.post("/project/create")
    async def create_project(
        request: Request,
        payload: dict = Body(...),
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        """Создать проект (project) и вернуть project_id + thread_id"""
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))

        business_name = current_user.get("business_name")
        agent_name = current_user.get("agent_name")
        project_title = payload.get("project_title")
        project_name = payload.get("project_name") or "Новый проект"
        project_id = str(uuid4())
        thread_id = str(uuid4())

        # Если клиент передал agent_id и он чужой - отвергаем
        agent_id = str(payload.get("agent_id"))
        agent_id_ = str(current_user.get("agent_id"))
        if agent_id != agent_id_:
            logging.warning("create_project: provided agent_id %s doesn't match session agent_id %s", payload.get("agent_id"), agent_id_)
            return JSONResponse({"error":"invalid_agent_id"}, status_code=403)

        # Инструменты
        tools = payload.get('tools') or []
        meta_obj = {"tools": tools, "emoji": payload.get("emoji") or "📝"}
        meta_json = json.dumps(meta_obj, ensure_ascii=False)

        try:
            # Сохраняем в bots.projects
            await db_conn.execute_query('''
                INSERT INTO bots.projects (
                    business_id, project_id, project_name, thread_id, agent_id, meta, created_at, updated_at
                ) VALUES ($1, $2, $3, $4, $5, $6, now(), now())
                ON CONFLICT (project_id) DO NOTHING
            ''', params=(user_id, project_id, project_name, thread_id, agent_id, meta_json))

            # Возвращаем данные из БД - гарантируем актуальные значения
            rows = await db_conn.execute_query('''
                SELECT project_id, thread_id, project_name, agent_id, created_at
                FROM bots.projects
                WHERE business_id = $1 AND project_id = $2
                LIMIT 1
            ''', params=(user_id, project_id), fetch=True)
            if rows:
                row = rows[0]
                project_id = str(row.get("project_id"))
                thread_id = str(row.get("thread_id"))
                project_name = row.get("project_name")

            # Сохраняем в bots.bot_customers
            await db_conn.execute_query('''
                INSERT INTO bots.bot_customers (
                    business_id, business_name, agent_id, agent_name, service,
                    access_token, phone_id, thread_id, project_id, customer_id, customer_name, customer_avatar, customer_message
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                ON CONFLICT (business_id, customer_id) 
                DO UPDATE
                    SET agent_id = EXCLUDED.agent_id,
                        agent_name = EXCLUDED.agent_name,
                        service = EXCLUDED.service,
                        access_token = EXCLUDED.access_token,
                        phone_id = EXCLUDED.phone_id,
                        thread_id = EXCLUDED.thread_id,
                        project_id = EXCLUDED.project_id,
                        customer_name = EXCLUDED.customer_name,
                        customer_avatar = EXCLUDED.customer_avatar,
                        customer_message = EXCLUDED.customer_message,
                        updated_at = CURRENT_TIMESTAMP
            ''', params=(user_id, business_name, agent_id, agent_name, "project",
                None, None, thread_id, project_id, project_id, project_name, None, json.dumps([], ensure_ascii=False)))
        except Exception as e:
            logging.exception("create_project: DB insert failed: %s", e)
            return JSONResponse({"error": "db_error"}, status_code=500)

        return JSONResponse({
            "project_id": project_id, "thread_id": thread_id, "title": project_name
        })


    @project_router.get("/project/list")
    async def list_projects(
        request: Request,
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))
        
        rows = await db_conn.execute_query("""
            SELECT project_id, project_name, created_at,
                (meta->>'pinned')::boolean AS pinned,
                (meta->>'pin_ts') AS pin_ts,
                (meta->>'emoji') AS emoji
            FROM bots.projects
            WHERE business_id = $1
            ORDER BY 
                COALESCE((meta->>'pinned')::boolean, false) ASC,
                COALESCE((meta->>'pin_ts')::timestamptz, updated_at, created_at) ASC
            LIMIT 100
        """, params=(user_id,), fetch=True)

        # Преобразуем в JSON
        out = []
        for r in rows:
            out.append({
                "project_id": str(r.get("project_id")),
                "title": r.get("project_name"),
                "emoji": r.get("emoji") or '📝',
                "created_at": r.get("created_at").isoformat() if r.get("created_at") else None,
                "pinned": bool(r.get("pinned")),
                "pin_ts": r.get("pin_ts"),
            })

        return JSONResponse(out)


    @project_router.get("/project/history/{project_id}")
    async def get_history(
        request: Request,
        project_id: str | UUID = None,
        test: bool = Query(False),
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))

        project_id = str(project_id)

        # Проверка права доступа к проекту
        rows = await db_conn.execute_query('''
            SELECT project_id, project_name, agent_id, thread_id
            FROM bots.projects
            WHERE business_id = $1 AND project_id = $2
            LIMIT 1
        ''', params=(user_id, project_id), fetch=True)
        if not rows:
            return JSONResponse([], status_code=200)

        project = rows[0]
        agent_id = str(project.get("agent_id")) if project.get("agent_id") else None
        thread_id = str(project.get("thread_id")) if project.get("thread_id") else None

        if test:
            buf = WSCONN_AGENT.get_buffer(str(agent_id))
            return buf

        try:
            # Получаем историю диалога
            rows_msgs = await get_bot_customer_messages(
                business_id = user_id, 
                agent_id = agent_id, 
                thread_id = thread_id,
                project_id = project_id 
            )
        except Exception as e:
            logging.exception("get_history: error fetching history: %s", e)
            rows_msgs = []

        # нормализация сообщений как в текущем коде
        messages = []
        for r in rows_msgs:
            try:
                created_at_raw = r.get("created_at")
                if isinstance(created_at_raw, str):
                    created_iso = created_at_raw
                else:
                    try:
                        created_iso = created_at_raw.astimezone(timezone.utc).isoformat()
                    except Exception:
                        created_iso = datetime.now(timezone.utc).isoformat()

                # поля из get_bot_customer_messages часто возвращаются как JSON-строки.
                def _load_field(val):
                    if val is None:
                        return None
                    if isinstance(val, str):
                        try:
                            return json.loads(val)
                        except Exception:
                            return _normalize_to_role_content(val)
                    if isinstance(val, dict):
                        return val
                    return _normalize_to_role_content(val)

                cust = _load_field(r.get("customer_message"))
                ass = _load_field(r.get("assistant_response"))
                biz = _load_field(r.get("business_response"))

                # добавляем пользовательское сообщение
                if cust and (cust.get("content") or cust.get("attachments")):
                    messages.append({
                        "role": cust.get("role") or "user",
                        "content": cust.get("content") or "",
                        "attachments": cust.get("attachments") or [],
                        "created_at": created_iso
                    })

                # добавляем ответ ассистента (если есть)
                if ass and (ass.get("content") or ass.get("attachments")):
                    messages.append({
                        "role": ass.get("role") or "assistant",
                        "content": ass.get("content") or "",
                        "attachments": ass.get("attachments") or [],
                        "created_at": created_iso
                    })

                # опционально добавляем business_response
                if biz and (biz.get("content") or biz.get("attachments")):
                    messages.append({
                        "role": biz.get("role") or "business",
                        "content": biz.get("content") or "",
                        "attachments": biz.get("attachments") or [],
                        "created_at": created_iso
                    })
            except Exception:
                logging.exception("get_history: error normalizing record: %s", r)

        # Сортируем по created_at
        def _parse_iso_to_dt(s):
            if not s:
                return datetime.min.replace(tzinfo=timezone.utc)
            try:
                dt = datetime.fromisoformat(s)
                # если dt naive — считаем его UTC
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                # приведение к UTC
                return dt.astimezone(timezone.utc)
            except Exception:
                return datetime.min.replace(tzinfo=timezone.utc)

        def _sort_key(m):
            ca = m.get("created_at") or ""
            return _parse_iso_to_dt(ca)
        messages.sort(key=_sort_key)

        return JSONResponse(messages)


    @project_router.delete("/project/delete/{project_id}")
    async def delete_project(
        request: Request, 
        project_id: str | UUID, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))
        project_id = str(project_id)

        try:
            # Удаляем проект
            await db_conn.execute_query('''
                DELETE FROM bots.projects
                WHERE business_id = $1 AND project_id = $2
            ''', params=(user_id, project_id))


            # Удаляем связанный bot_customers
            await db_conn.execute_query('''
                DELETE FROM bots.bot_customers
                WHERE business_id = $1 AND project_id = $2
            ''', params=(user_id, project_id))

            # Удаляем связанный bot_customer_messages
            await db_conn.execute_query('''
                DELETE FROM bots.bot_customer_messages
                WHERE business_id = $1 AND project_id = $2
            ''', params=(user_id, project_id))
        except Exception:
            logging.exception("delete_project: DB delete failed")
            return JSONResponse({"error": "db_error"}, status_code=500)

        await delete_bot_customer_history(user_id, project_id)

        return JSONResponse({"ok": True, "project_id": project_id})





    # GET current project knowledge selection
    @project_router.get("/project/{project_id}/knowledge")
    async def get_project_knowledge(
        request: Request,
        project_id: str, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))
        project_id = str(project_id)

        rows = await db_conn.execute_query('''
            SELECT meta
            FROM bots.projects
            WHERE business_id = $1 AND project_id = $2
            LIMIT 1
        ''', params=(user_id, project_id), fetch=True)
        if not rows:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)

        meta = rows[0].get("meta") or {}
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {}

        return JSONResponse({
            "ok": True,
            "knowledge_mode": meta.get("knowledge_mode"),
            "knowledge_active": meta.get("knowledge_active") or []
        })


    # POST update project knowledge selection
    @project_router.post("/project/{project_id}/knowledge")
    async def update_project_knowledge(
        request: Request,
        project_id: str,
        payload: dict = Body(...),
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))
        project_id = str(project_id)

        mode = payload.get("mode")
        sources = payload.get("sources") or []

        if mode not in ("all", "pinned", "selected"):
            return JSONResponse({"ok": False, "error": "invalid_mode"}, status_code=400)

        # persist via merge into meta jsonb
        try:
            meta_patch = json.dumps({"knowledge_mode": mode, "knowledge_active": sources}, ensure_ascii=False)
            await db_conn.execute_query('''
                UPDATE bots.projects
                SET meta = COALESCE(meta, '{}'::jsonb) || $1::jsonb,
                    updated_at = now()
                WHERE business_id = $2 AND project_id = $3
            ''', params=(meta_patch, user_id, project_id))
        except Exception as e:
            logging.exception("update_project_knowledge failed: %s", e)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "mode": mode, "sources": sources})


    @project_router.post("/project/rename/{project_id}")
    async def rename_project(
        request: Request,
        project_id: str | UUID,
        payload: dict = Body(...),
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        """Переименовать проект. Ожидает { "title": "Новое имя проекта" } в теле запроса.
        Возвращает { ok: True, project_id, title } при успехе.
        """
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))
        project_id = str(project_id)

        new_title = (payload.get("title") or payload.get("project_name") or "").strip()
        if not new_title:
            return JSONResponse({"ok": False, "error": "empty_title"}, status_code=400)

        # Опционально ограничим длину
        if len(new_title) > 250:
            return JSONResponse({"ok": False, "error": "title_too_long"}, status_code=400)

        try:
            # Обновим имя проекта
            await db_conn.execute_query('''
                UPDATE bots.projects
                    SET project_name = $1,
                        updated_at = now()
                WHERE business_id = $2 AND project_id = $3
            ''', params=(new_title, user_id, project_id))

            # Обновим связанный customer_name в bot_customers (если используется как отображаемое имя проекта)
            try:
                await db_conn.execute_query('''
                    UPDATE bots.bot_customers
                        SET customer_name = $1,
                            updated_at = now()
                    WHERE business_id = $2 AND project_id = $3
                ''', params=(new_title, user_id, project_id))
            except Exception:
                logging.exception("rename_project: failed to update bot_customers customer_name")
        except Exception as e:
            logging.exception("rename_project: DB update failed: %s", e)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "project_id": project_id, "title": new_title})


    @project_router.post("/project/{project_id}/pin")
    async def set_project_pin(
        request: Request,
        project_id: str, 
        payload: dict = Body(...), 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))
        pinned = bool(payload.get("pinned"))

        try:
            # сохраняем флаг pinned и время pin_ts
            if pinned:
                meta_patch = json.dumps({"pinned": True, "pin_ts": datetime.now(timezone.utc).isoformat()}, ensure_ascii=False)
            else:
                meta_patch = json.dumps({"pinned": False, "pin_ts": None}, ensure_ascii=False)
            await db_conn.execute_query('''
                UPDATE bots.projects
                    SET meta = COALESCE(meta, '{}'::jsonb) || $1::jsonb,
                        updated_at = now()
                WHERE business_id = $2 AND project_id = $3
            ''', params=(meta_patch, user_id, project_id))
        except Exception as e:
            logging.exception("set_project_pin failed: %s", e)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)
        return JSONResponse({"ok": True, "pinned": pinned})


    @project_router.post("/project/{project_id}/emoji")
    async def set_project_emoji(
        request: Request,
        project_id: str,
        payload: dict = Body(...),
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_optional_entity)
    ):
        await authorization_check(request, role, current_user)
        if role == "user":
            user_id = str(current_user.get("user_id"))
        elif role == "business":
            user_id = str(current_user.get("business_id"))

        emoji = (payload.get("emoji") or "").strip()
        if not emoji:
            return JSONResponse({"ok": False, "error": "empty_emoji"}, status_code=400)
        
        # валидируй длину/символы при необходимости
        if len(emoji) > 4:
            emoji = emoji[:4]

        try:
            meta_patch = json.dumps({"emoji": emoji}, ensure_ascii=False)
            await db_conn.execute_query('''
                UPDATE bots.projects
                    SET meta = COALESCE(meta, '{}'::jsonb) || $1::jsonb,
                        updated_at = now()
                WHERE business_id = $2 AND project_id = $3
            ''', params=(meta_patch, user_id, project_id))
        except Exception as e:
            logging.exception("set_project_emoji failed: %s", e)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)
        return JSONResponse({"ok": True, "emoji": emoji})




    # POST /project/{project_id}/calendar/events
    @project_router.post("/project/{project_id}/calendar/events")
    async def project_create_event(
        request: Request,
        project_id: str,
        payload: dict = Body(...),
        role: str | None = Cookie(None),
        current_user: dict = Depends(get_current_entity)
    ):
        # Проверки доступа
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        if role == "business":
            user_id = str(current_user.get("business_id"))
        else:
            user_id = str(current_user.get("user_id"))

        # Проверим, что проект принадлежит этому business/user
        rows = await db_conn.execute_query("""
            SELECT project_id, meta 
            FROM bots.projects 
            WHERE business_id = $1 AND project_id = $2 
            LIMIT 1
        """, params=(user_id, str(project_id)), fetch=True)
        if not rows:
            raise HTTPException(status_code=403, detail="Project not found or access denied")

        # Проверка: проект подключил инструмент calendar (опционально)
        meta = rows[0].get("meta") or {}
        try:
            if isinstance(meta, str):
                meta = json.loads(meta)
        except Exception:
            meta = {}
        if "tools" in meta and "calendar" not in (meta.get("tools") or []):
            pass

        # Валидация payload - минимально ожидаемые поля
        title = payload.get("title")
        start_date = payload.get("start_date")
        start_time = payload.get("start_time")
        if not title or not start_date or not start_time:
            raise HTTPException(status_code=400, detail="Missing required fields: title/start_date/start_time")

        # Создаём запись в mxr.calendar
        task_id = str(uuid.uuid4())
        try:
            result = await db_conn.execute_query("""
                INSERT INTO mxr.calendar (user_id, role, task_id, title, description, start_date, end_date, start_time, end_time, status)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING *;
            """, params=(user_id, role, task_id, title, payload.get("description"),
                        payload.get("start_date"), payload.get("end_date"),
                        payload.get("start_time"), payload.get("end_time"),
                        payload.get("status") or "none"), fetch=True)
        except Exception as e:
            logging.exception("project_create_event failed")
            raise HTTPException(status_code=500, detail=f"DB error: {e}")

        record = dict(result[0])
        payload = jsonable_encoder(record)

        # опционально: Location на только-что созданный ресурс
        location = f"/project/{project_id}/calendar/tasks/{payload.get('task_id')}"
        headers = {"Location": location}

        return JSONResponse(status_code=status.HTTP_201_CREATED, content=payload, headers=headers)