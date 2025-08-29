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

ROLE_LABELS = {
    "main": "Главный AI-агент",
    "consultant": "AI-консультант",
    "salesperson": "AI-продавец",
    "recruiter": "AI-рекрутер",
}
STYLE_LABELS = {
    "nonformal": "Не формальный",
    "formal": "Формальный",
    "personal": "Персональный"
}
STYLE_LABELS_REVERSE = {v: k for k, v in STYLE_LABELS.items()}

class ShopAccess(BaseModel):
    access: bool


async def _ensure_agent_belongs_to_business(business_id: str, agent_id: str) -> dict | None:
    """Вспомогательная: возвращаем строку агента или None"""
    try:
        rows = await db_conn.execute_query("""
            SELECT agent_id, agent_name, agent_role, is_main, agent_channels
            FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
            LIMIT 1
        """, params=(business_id, agent_id), fetch=True)
    except Exception:
        return None
    return dict(rows[0]) if rows else None

def _service_candidates_for_channel(channel: str) -> list[str]:
    """Возвращает набор возможных значений поля service в bot_customers для данного channel.
    """
    if not channel:
        return []
    c = channel.lower()
    if c in ("instagram",):
        return ["instagram"]
    if c in ("whatsapp", "waba", "waba_business", "whatsapp_business_account"):
        return ["whatsapp", "waba", "whatsapp_business_account"]
    if c in ("telegram",):
        return ["telegram"]
    return [c]



def agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/create", response_class=HTMLResponse)
    async def get_create_agent(request: Request, current_user: dict = Depends(get_current_entity)):
        """Форма создания нового агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("agent/agent-create.html", {
            "request": request, "is_owner": is_owner
        })


    @business_router.post("/business/agent/create")
    async def post_create_agent(
        request: Request,
        agent_role: str = Form(...),
        agent_name: str = Form(...),
        agent_style: str = Form(...),
        current_user: dict = Depends(get_current_entity),
    ):
        """Создаёт новый агент. 
        Первый агент для business становится is_main=True и записывается в role.businesses.agent_id
        """
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        made_main = False
        agent_id = str(uuid.uuid4())
        business_id = current_user.get("business_id")
        agent_style = re.sub(r'\s*\(.*\)\s*', '', (agent_style or '')).strip()
        agent_role_key = (agent_role or "").strip()
        agent_role_label = ROLE_LABELS.get(agent_role_key, agent_role_key)
        created_at = datetime.datetime.now(datetime.timezone.utc)

        try:
            # Вставляем агента с is_main = FALSE (по умолчанию считаем, что он не основной)
            await db_conn.execute_query("""
                INSERT INTO bots.agent_configs (
                    business_id, agent_id, agent_role_key, agent_role, agent_name, agent_style, is_main, created_at) 
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """, params=(business_id, agent_id, agent_role_key, agent_role_label, agent_name, agent_style, False, created_at), fetch=False,)
        except Exception as e:
            logging.error(f"Ошибка при вставке agent_configs для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
    
        try:
            # Если это первый агент - делаем его primary в role.businesses
            res = await db_conn.execute_query("""
                UPDATE role.businesses
                    SET agent_id = $2, agent_name = $3
                WHERE business_id = $1 AND agent_id IS NULL
                RETURNING agent_id
            """, params=(business_id, agent_id, agent_name), fetch=True)
            made_main = bool(res)
        except Exception as e:
            made_main = False
            logging.error(f"Ошибка при обновлении businesses для business_id={business_id}: {e}", exc_info=True)
        
        # Если мы стали main - пометим это в agent_configs и сбросим у остальных
        if made_main:
            try:
                # Обновляем только что вставленный агент - ставим is_main = TRUE и корректируем роль
                main_key = 'main'
                main_label = ROLE_LABELS.get(main_key, main_key)
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs
                        SET is_main = TRUE, agent_role_key = $3, agent_role = $4
                    WHERE business_id = $1 AND agent_id = $2
                """, params=(business_id, agent_id, main_key, main_label), fetch=False)

                # Сбрасываем is_main у всех остальных агентов бизнеса (защита от рассинхронизации)
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs
                        SET is_main = FALSE
                    WHERE business_id = $1 AND agent_id <> $2
                """, params=(business_id, agent_id), fetch=False)
            except Exception as e:
                logging.warning(f"Не удалось сбросить is_main у других агентов для business_id={business_id}: {e}")
                request.session["warning"] = "Агент создан, но не удалось пометить его как основной"
        else:
            # Если не main - можно явно убедиться, что is_main = FALSE (опционально)
            try:
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs
                        SET is_main = FALSE
                    WHERE business_id = $1 AND agent_id = $2
                """, params=(business_id, agent_id), fetch=False,)
            except Exception as e:
                logging.warning(f"Не удалось установить is_main=False для нового агента business_id={business_id}, agent_id={agent_id}: {e}")

        request.session["success"] = "AI-агент успешно создан"
        return RedirectResponse("/business/agents", status_code=303)


    @business_router.get("/business/agent/dashboard", response_class=HTMLResponse)
    async def get_agent_home(request: Request, current_user: dict = Depends(get_current_entity)):
        """Страница агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли AI-агент
        agent_role = None
        is_owner = bool(current_user.get("mxr"))
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        rows = await db_conn.execute_query("""
            SELECT agent_role 
            FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)
        if rows:
            agent_role = rows[0].get("agent_role")

        return templates.TemplateResponse("agent/dashboard-agents.html", {
            "request": request, "agent_id": agent_id, "agent_role": agent_role, "is_owner": is_owner
        })


    @business_router.get("/business/agents", response_class=HTMLResponse)
    async def list_agents(request: Request, current_user: dict = Depends(get_current_entity)):
        """Список всех агентов для текущего бизнеса"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))

        try:
            # Проверяем, есть ли AI-агент
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_role, agent_active, agent_channels, agent_icon, is_main, created_at
                FROM bots.agent_configs
                WHERE business_id = $1
                ORDER BY 
                    is_main DESC, created_at ASC
            """, params=(business_id,), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при получении agents для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка получения агентов")

        mapped = []
        agents = rows or []
        for a in agents:
            a2 = dict(a)
            a2['agent_role'] = ROLE_LABELS.get(a2.get('agent_role'), a2.get('agent_role'))
            
            # Нормализация agent_channels
            ch = a2.get('agent_channels')
            if ch is None:
                a2['agent_channels'] = []
            elif isinstance(ch, str):
                try:
                    a2['agent_channels'] = json.loads(ch)
                except Exception:
                    a2['agent_channels'] = []
            else:
                a2['agent_channels'] = list(ch)

            mapped.append(a2)

        icon_map = {
            'instagram': '/mixlink/basic/images/instagram-color-icon.svg',
            'waba': '/mixlink/basic/images/waba-color-icon.svg',
            'whatsapp_business_account': '/mixlink/basic/images/waba-color-icon.svg',
            'whatsapp': '/mixlink/basic/images/whatsapp-color-icon.svg',
            'telegram': '/mixlink/basic/images/telegram-color-icon.svg',
        }

        return templates.TemplateResponse("agent/agents.html", {
            "request": request, "agents": mapped, "current_user": current_user, "agent_service": icon_map
        })


    @business_router.get("/business/agent/access", response_class=HTMLResponse)
    async def get_agent_access(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-access.html", 
            {"request": request, "agent_id": current_user.get("agent_id")}
        )


    @business_router.get("/business/agent/tariff", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request, current_user: dict = Depends(get_current_entity)):
        """Тарифы"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-tariff.html", {"request": request})

    @business_router.get("/business/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(
        request: Request, 
        agent_id: uuid.UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        """Управление навыками агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id и business_id
        agent_id = str(agent_id)
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        try:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_style, agent_role, agent_role_key,
                    agent_active, agent_icon, is_main, agent_channels, created_at
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
                LIMIT 1
            """, params=(business_id, agent_id), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при получении агента {agent_id} для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка получения агента")
        if not rows:
            request.session["error"] = "Агент не найден или не принадлежит вашему бизнесу"
            return RedirectResponse(url="/business/agents", status_code=303)

        agent_row = serialize_record(rows[0])

        # Нормализация agent_channels
        try:
            ch = agent_row.get("agent_channels") or []
            if isinstance(ch, str):
                try:
                    ch = json.loads(ch)
                except Exception:
                    ch = []
            if not isinstance(ch, (list, tuple)):
                ch = []
        except Exception:
            ch = []
        agent_row["agent_channels"] = ch
        # agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role"), agent_row.get("agent_role"))
        # agent_row["agent_role_key"] = agent_row.get("agent_role_key") or ""

        agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role_key"), agent_row.get("agent_role"))
        agent_row["agent_role_key"] = agent_row.get("agent_role_key") or ""
        raw_style = agent_row.get("agent_style") or ""
        if raw_style in STYLE_LABELS:
            style_key = raw_style
        else:
            style_key = STYLE_LABELS_REVERSE.get(raw_style, "")
        agent_row["agent_style_key"] = style_key
        agent_row["agent_style"] = STYLE_LABELS.get(style_key, raw_style)

        return templates.TemplateResponse("agent/agent-skills.html", {"request": request, "agent": agent_row})

    
    @business_router.get("/business/agent/{agent_id}", response_class=HTMLResponse)
    async def get_agent_page(request: Request, agent_id: UUID, current_user: dict = Depends(get_current_entity)):
        """Страница конкретного агента (просмотр / переключение активности)"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        agent_id = str(agent_id)
        business_id = str(current_user.get("business_id"))

        try:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_style, agent_role, agent_role_key,
                    agent_active, agent_icon, is_main, agent_channels, created_at
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
                LIMIT 1
            """, params=(business_id, agent_id), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при получении агента {agent_id} для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка получения агента")
        if not rows:
            request.session["error"] = "Агент не найден или не принадлежит вашему бизнесу"
            return RedirectResponse(url="/business/agents", status_code=303)

        agent_row = serialize_record(rows[0])

        # Нормализация agent_channels
        try:
            ch = agent_row.get("agent_channels") or []
            if isinstance(ch, str):
                try:
                    ch = json.loads(ch)
                except Exception:
                    ch = []
            if not isinstance(ch, (list, tuple)):
                ch = []
        except Exception:
            ch = []
        agent_row["agent_channels"] = ch
        # agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role"), agent_row.get("agent_role"))
        # agent_row["agent_role_key"] = agent_row.get("agent_role_key") or ""

        agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role_key"), agent_row.get("agent_role"))
        agent_row["agent_role_key"] = agent_row.get("agent_role_key") or ""
        raw_style = agent_row.get("agent_style") or ""
        if raw_style in STYLE_LABELS:
            style_key = raw_style
        else:
            style_key = STYLE_LABELS_REVERSE.get(raw_style, "")
        agent_row["agent_style_key"] = style_key
        agent_row["agent_style"] = STYLE_LABELS.get(style_key, raw_style)


        return templates.TemplateResponse("agent/agent.html", {"request": request, "agent": agent_row})
    
    
    @business_router.post("/business/agent/{agent_id}/channels", response_class=JSONResponse)
    async def update_agent_channels(agent_id: str, request: Request, current_user: dict = Depends(get_current_entity)):
        """AJAX: сохранить список каналов для агента (agent_channels JSONB)"""
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)

        business_id = str(current_user.get("business_id"))
        agent_id = str(agent_id)

        # Попробуем принять JSON тело, иначе form
        try:
            payload = await request.json()
            channels_raw = payload.get("channels", [])
        except Exception:
            form = await request.form()
            try:
                channels_raw = form.getlist("agent_channel")
            except Exception:
                ch = form.get("agent_channel")
                if not ch:
                    channels_raw = []
                elif isinstance(ch, (list, tuple)):
                    channels_raw = list(ch)
                else:
                    channels_raw = [ch]

        # Нормализация и валидация
        ALLOWED_CHANNELS = {"waba", "whatsapp", "whatsapp_business_account", "instagram", "telegram"}
        channels = []
        seen = set()
        for c in (channels_raw or []):
            if not c: 
                continue
            cc = str(c).strip().lower()
            if cc in ALLOWED_CHANNELS and cc not in seen:
                channels.append(cc)
                seen.add(cc)

        try:
            # Сохраняем в БД
            await db_conn.execute_query("""
                UPDATE bots.agent_configs
                    SET agent_channels = $3::jsonb, 
                        updated_at = $4
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id, json.dumps(channels), datetime.datetime.now(datetime.timezone.utc)), fetch=False)
        except Exception as e:
            logging.error(f"Не удалось сохранить agent_channels для business_id={business_id}, agent_id={agent_id}: {e}", exc_info=True)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "agent_channels": channels})

    @business_router.get("/business/agent/{agent_id}/edit", response_class=HTMLResponse)
    async def get_agent_edit(request: Request, agent_id: UUID, current_user: dict = Depends(get_current_entity)):
        """Опциональная страница редактирования агента (если нужно)"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        agent_id = str(agent_id)
        business_id = str(current_user.get("business_id"))

        try:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_style, agent_role, agent_role_key, agent_active, agent_channels
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
                LIMIT 1
            """, params=(business_id, agent_id), fetch=True)
        except Exception as e:
            logging.error("Ошибка получения агента для редактирования: %s", e, exc_info=True)
            request.session["error"] = "Ошибка получения данных"
            return RedirectResponse(url=f"/business/agent/{agent_id}", status_code=303)

        if not rows:
            request.session["error"] = "Агент не найден"
            return RedirectResponse(url="/business/agents", status_code=303)

        agent_row = serialize_record(rows[0])

        try:
            ch = agent_row.get("agent_channels") or []
            if isinstance(ch, str):
                ch = json.loads(ch)
            if not isinstance(ch, (list, tuple)):
                ch = []
        except Exception:
            ch = []
        agent_row["agent_channels"] = ch
        agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role_key"), agent_row.get("agent_role"))

        return templates.TemplateResponse("agent/agent-edit.html", {"request": request, "agent": agent_row})


    @business_router.post("/business/agent/{agent_id}/edit", response_class=JSONResponse)
    async def post_agent_edit(agent_id: str, request: Request, current_user: dict = Depends(get_current_entity)):
        """AJAX: сохранить изменения агента (имя, роль, стиль)"""
        if not current_user:
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)

        business_id = str(current_user.get("business_id"))
        agent_id = str(agent_id)

        # принять JSON или form
        try:
            payload = await request.json()
        except Exception:
            form = await request.form()
            payload = dict(form)

        agent_name = (payload.get("agent_name") or "").strip()
        agent_role_key = (payload.get("agent_role_key") or "").strip()
        agent_style = (payload.get("agent_style") or "").strip()

        if not agent_name:
            return JSONResponse({"ok": False, "error": "agent_name_required"}, status_code=400)

        # Ограничим возможность выставлять main только владельцу (mxr)
        if agent_role_key == "main" and not bool(current_user.get("mxr")):
            return JSONResponse({"ok": False, "error": "forbidden_role_change"}, status_code=403)

        # Подготовка лейбла
        agent_role_label = ROLE_LABELS.get(agent_role_key, agent_role_key)

        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            await db_conn.execute_query("""
                UPDATE bots.agent_configs
                    SET agent_name = $3,
                        agent_role_key = $4,
                        agent_role = $5,
                        agent_style = $6,
                        updated_at = $7
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id, agent_name, agent_role_key, agent_role_label, agent_style, now), fetch=False)
        except Exception as e:
            logging.exception("Не удалось обновить агента %s для бизнеса %s", agent_id, business_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        # Если роль стала main и пользователь имеет право — пометить остальные is_main=False и is_main=True у этого
        if agent_role_key == "main" and bool(current_user.get("mxr")):
            try:
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs 
                        SET is_main = FALSE 
                    WHERE business_id = $1 AND agent_id <> $2
                """, params=(business_id, agent_id), fetch=False)
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs 
                        SET is_main = TRUE 
                    WHERE business_id = $1 AND agent_id = $2
                """, params=(business_id, agent_id), fetch=False)
                await db_conn.execute_query("""
                    UPDATE role.businesses 
                        SET agent_id = $2, agent_name = $3 
                    WHERE business_id = $1
                """, params=(business_id, agent_id, agent_name), fetch=False)
            except Exception:
                logging.exception("Не удалось пометить агента как главный после изменения роли")

        try:
            # Вернем актуальные данные в ответе
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_style, agent_role, agent_role_key
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
                LIMIT 1
            """, params=(business_id, agent_id), fetch=True)
            agent_row = serialize_record(rows[0]) if rows else {}
        except Exception:
            agent_row = {"agent_id": agent_id, "agent_name": agent_name, "agent_style": agent_style, "agent_role": agent_role_label, "agent_role_key": agent_role_key}

        return JSONResponse({"ok": True, "agent": agent_row})


    @business_router.post("/business/agent/{agent_id}/delete")
    async def delete_agent(agent_id: str, request: Request, current_user: dict = Depends(get_current_entity)):
        """Удалить AI-агента"""
        """Удалить конкретного AI-агента; если удаляем основной - повышаем в статусе самый ранний оставшийся агент"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        agent_id = str(agent_id)
        business_id = str(current_user["business_id"])

        try:
            # Убедимся, что агент принадлежит бизнесу
            row = await db_conn.execute_query("""
                SELECT agent_id, is_main
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=True)
            if not row:
                request.session["error"] = "Агент не найден или не принадлежит вашему бизнесу"
                return RedirectResponse(url="/business/agents", status_code=303)

            was_main = bool(row[0].get("is_main", False))

            # Удаляем все данные агента в bot_configs
            await db_conn.execute_query("""
                DELETE FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=False)

            if was_main:
                # Находим самый ранний оставшийся агент и делаем его основным
                new_main = await db_conn.execute_query("""
                    SELECT agent_id, agent_name
                    FROM bots.agent_configs
                    WHERE business_id = $1
                    ORDER BY created_at ASC
                    LIMIT 1
                """, params=(business_id,), fetch=True)

                if new_main:
                    new_main_id = new_main[0]["agent_id"]
                    new_main_name = new_main[0]["agent_name"]
                    await db_conn.execute_query("""
                        UPDATE bots.agent_configs
                            SET is_main = TRUE
                        WHERE agent_id = $1
                    """, params=(new_main_id,), fetch=False)

                    await db_conn.execute_query("""
                        UPDATE role.businesses
                            SET agent_id = $2, agent_name = $3
                        WHERE business_id = $1
                    """, params=(business_id, new_main_id, new_main_name), fetch=False)
                else:
                    # Агентов больше нет - сбрасываем agent_id в бизнесе
                    await db_conn.execute_query("""
                        UPDATE role.businesses
                            SET agent_id = NULL, agent_name = NULL
                        WHERE business_id = $1
                    """, params=(business_id,), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при удалении AI-агента для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Не удалось удалить AI-агента")

        # Сообщение об успешном удалении
        request.session["success"] = "AI-агент успешно удалён"
        return RedirectResponse(url="/business/agents", status_code=303)


    @business_router.post("/business/agent/{agent_id}/toggle_active", response_class=JSONResponse)
    async def toggle_agent_active(agent_id: str, request: Request, current_user: dict = Depends(get_current_entity)):
        """Toggle agent_active (AJAX)"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
    
        business_id = current_user.get("business_id")
        agent_id = str(agent_id)

        # Проверяем принадлежность агента компании и текущий статус
        row = await db_conn.execute_query("""
            SELECT agent_active, agent_channels
            FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id), fetch=True)
        if not row:
            raise HTTPException(status_code=404, detail="Agent not found")

        current = bool(row[0].get("agent_active", False))
        new_val = not current

        try:
            # Нормализация каналов агента (вытаскиваем agent_channels прямо из строки)
            ch = row[0].get("agent_channels") or []
            if isinstance(ch, str):
                ch = json.loads(ch)
            if not isinstance(ch, (list, tuple)):
                ch = []
        except Exception:
            ch = []

        # Преобразуем каждый канал в список кандидатов service
        service_candidates = []
        svc_to_channels = {}
        for c in ch:
            for cand in _service_candidates_for_channel(c):
                if cand not in service_candidates:
                    service_candidates.append(cand)
                svc_to_channels.setdefault(cand, set()).add(c)

        try:
            if new_val:
                # включаем агента - переводим чаты по соответствующим сервисам в агентский режим
                for svc in service_candidates:
                    await db_conn.execute_query("""
                        UPDATE bots.bot_customers 
                            SET manual_response = FALSE,
                                manual_response_expires_at = NULL,
                                updated_at = CURRENT_TIMESTAMP
                        WHERE business_id = $1 AND LOWER(COALESCE(service, '')) LIKE $2
                    """, params=(business_id, f"%{svc.lower()}%"), fetch=False)
            else:
                # выключаем агента - ставим manual_response = TRUE
                # НО: делаем это только если НЕТ других активных агентов, поддерживающих тот же канал
                for svc in service_candidates:
                    channels_for_svc = list(svc_to_channels.get(svc, []))
                    # проверим для каждого исходного канала - есть ли другой активный агент, который его поддерживает
                    other_active_exists = False
                    for original_channel in channels_for_svc:
                        rows_other = await db_conn.execute_query("""
                            SELECT 1 FROM bots.agent_configs
                            WHERE business_id = $1 
                                AND agent_active = TRUE 
                                AND agent_id <> $2
                                AND agent_channels @> $3::jsonb
                            LIMIT 1
                        """, params=(business_id, agent_id, json.dumps([original_channel])), fetch=True)
                        if rows_other:
                            other_active_exists = True
                            break

                    if other_active_exists:
                        # другой агент поддерживает этот канал - не трогаем чаты для svc
                        logging.info("Skip setting manual_response=TRUE for service=%s because other active agent found", svc)
                        continue

                    # нет других активных агентов - безопасно включаем ручной режим для чатов этого сервиса
                    await db_conn.execute_query("""
                        UPDATE bots.bot_customers
                            SET manual_response = TRUE, 
                                updated_at = CURRENT_TIMESTAMP
                        WHERE business_id = $1 AND LOWER(COALESCE(service, '')) LIKE $2
                    """, params=(business_id, f"%{svc.lower()}%"), fetch=False)
        except Exception:
            logging.exception("Failed to update bot_customers manual_response for business=%s agent=%s", business_id, agent_id)

        # Обновляем статус AI-агента
        await db_conn.execute_query("""
            UPDATE bots.agent_configs 
                SET agent_active = $3, 
                    updated_at = $4
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id, new_val, datetime.datetime.now(datetime.timezone.utc)), fetch=False)

        return JSONResponse({"ok": True, "agent_id": agent_id, "agent_active": new_val})


    @business_router.get("/business/agent/{agent_id}/shop-access")
    async def get_shop_access(agent_id: str = Path(...), current_user: dict = Depends(get_current_entity)):
        if not current_user:
            return JSONResponse({"access": False}, status_code=401)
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

    @business_router.put("/business/agent/{agent_id}/shop-access")
    async def set_shop_access(
        agent_id: str = Path(...), payload: ShopAccess = ..., current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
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


    @business_router.get("/business/agent/{agent_id}/calendar-access")
    async def get_shop_access(agent_id: str = Path(...), current_user: dict = Depends(get_current_entity)):
        if not current_user:
            return JSONResponse({"access": False}, status_code=401)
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

    @business_router.put("/business/agent/{agent_id}/calendar-access")
    async def set_shop_access(
        agent_id: str = Path(...), payload: ShopAccess = ..., current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        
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
    









