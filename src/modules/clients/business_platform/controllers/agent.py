import uuid
import json
import logging
import markdown
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, HTTPException, Path
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.bots.agent_instructions import get_business_product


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
        agent_name: str = Form(...),
        bot_style: str = Form(...),
        current_user: dict = Depends(get_current_entity),
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))

        try:
            # Проверяем, есть ли уже agent_id
            rows = await db_conn.execute_query("""
                SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
            """, params=(business_id,))
        except Exception as e:
            logging.error(f"Ошибка при выборке agent_configs для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка доступа к базе данных")
        
        if rows and rows[0].get("agent_id"):
            agent_id = rows[0]["agent_id"]
        else:
            agent_id = str(uuid.uuid4())

        try:
            # Создаем или обновляем данные агента
            await db_conn.execute_query("""
                INSERT INTO bots.agent_configs (
                    business_id, agent_id, agent_name, agent_style)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (business_id, agent_id)
                DO UPDATE SET
                    agent_name = EXCLUDED.agent_name,
                    agent_style = EXCLUDED.agent_style;
            """, params=(business_id, agent_id, agent_name, bot_style), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при вставке / обновлении agent_configs для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        
        try:
            # Обновим таблицу businesses
            await db_conn.execute_query("""
                UPDATE role.businesses
                SET agent_id = $1
                WHERE business_id = $2;
            """, params=(agent_id, business_id), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при обновлении businesses для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        
        try:
            # Проверяем, что запись действительно создалась / обновилась
            check = await db_conn.execute_query("""
                SELECT agent_id FROM bots.agent_configs WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id))
        except Exception as e:
            logging.error(f"Ошибка при проверке записи agent_configs для agent_id={agent_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        if not check:
            logging.error(f"Не удалось создать запись в bots.agent_configs для agent_id={agent_id}")
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        
        return RedirectResponse("/business/agent", status_code=303)



    @business_router.get("/business/agent", response_class=HTMLResponse)
    async def get_agent_home(request: Request, current_user: dict = Depends(get_current_entity)):
        """Страница агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли AI-агент
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("agent/agent.html", {
            "request": request, "agent_id": agent_id, "is_owner": is_owner
        })

    @business_router.get("/business/agent/knowledge", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        return templates.TemplateResponse("agent/agent-knowledge.html", {"request": request})
    
    @business_router.get("/business/agent/access", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        return templates.TemplateResponse("agent/agent-access.html", {"request": request, "agent_id": current_user.get("agent_id")})

    @business_router.get("/business/agent/tariff", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request, current_user: dict = Depends(get_current_entity)):
        """Тарифы"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        return templates.TemplateResponse("agent/agent-tariff.html", {"request": request})
    

    @business_router.get("/business/agent/scripts", response_class=HTMLResponse)
    async def get_agent_scripts(request: Request, current_user: dict = Depends(get_current_entity)):
        """Воронка и скрипты продаж"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
    
        try:
            row = await db_conn.execute_query("""
                SELECT agent_scripts 
                FROM bots.agent_configs 
                WHERE business_id = $1 AND agent_id = $2
            """, params=(str(business_id), str(agent_id),), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при загрузке скриптов для {business_id}: {e}", exc_info=True)
            request.session["error"] = "Ошибка при загрузке скриптов"
            return RedirectResponse("/business/agent", status_code=303)
        scripts = json.loads(row[0]["agent_scripts"]) if row else []

        return templates.TemplateResponse("agent/agent-scripts.html", {
            "request": request, "scripts": scripts
        })

    @business_router.post("/business/agent/scripts")
    async def post_agent_scripts(request: Request, current_user: dict = Depends(get_current_entity)):
        """Сохранение скриптов продаж из JS"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        payload_list = await request.json()
        payload = json.dumps(payload_list, ensure_ascii=False)

        try:
            # Обновляем скрипты агента
            await db_conn.execute_query("""
                UPDATE bots.agent_configs
                SET agent_scripts = $1, updated_at = CURRENT_TIMESTAMP
                WHERE business_id = $2 AND agent_id = $3
            """, params=(payload, str(business_id), str(agent_id),), fetch=False)
            return JSONResponse(status_code=200, content={"status": "ok"})
        except Exception as e:
            logging.error(f"Ошибка при сохранении скриптов для {business_id}: {e}", exc_info=True)
            return JSONResponse(status_code=500, content={"detail": "Ошибка сервера"})





    @business_router.get("/business/agent/instructions", response_class=HTMLResponse)
    async def get_agent_instructions(request: Request, current_user: dict = Depends(get_current_entity)):
        """Инструкция AI-агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)

        try:
            # Извлекатем данные для инструкции агента
            rows = await db_conn.execute_query("""
                SELECT agent_business_data, agent_scripts
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(str(business_id), str(agent_id),), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при загрузке agent_business_data для {business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка при работе с БД")

        # Получаем сырые значения
        raw_instructions = rows[0].get("agent_business_data") if rows else None
        raw_scripts = rows[0].get("agent_scripts") if rows else None

        # Если JSONB вернулся как dict/list, сериализуем в красивый JSON
        if isinstance(raw_scripts, (dict, list)):
            parsed_scripts = raw_scripts
        else:
            try:
                parsed_scripts = json.loads(raw_scripts)
            except Exception:
                parsed_scripts = []

        # Берём оригинальные текстовые инструкции
        base_md = raw_instructions or ""
        base_md = "" if base_md is None or base_md.strip() == "[]" else base_md.strip()

        # Генерируем Markdown для скриптов
        scripts_md_lines = []
        if parsed_scripts:
            scripts_md_lines.append("## Скрипты AI‑агента")
            for step in parsed_scripts:

                # Заголовок шага
                title = step.get("title", "Без названия")
                scripts_md_lines.append(f"### {title}")

                # Ответы
                replies = step.get("replies", {})
                for kind in ("positive", "negative"):
                    items = replies.get(kind, [])
                    if items:
                        kind_label = "Позитивные" if kind == "positive" else "Негативные"
                        scripts_md_lines.append(f"- **{kind_label} ответы:**")
                        for r in items:
                            agent_txt = r.get("agent", "").strip()
                            client_txt = r.get("client", "").strip()
                            scripts_md_lines.append(
                                f"  - *Агент:* «{agent_txt}»  \n    *Клиент:* «{client_txt}»"
                            )
            scripts_md = "\n".join(scripts_md_lines)
        else:
            scripts_md = ""

        # Собираем единый plain-text (без какого-либо форматирования)
        full_text = "\n\n".join(filter(None, [base_md, scripts_md]))
        full_html = markdown.markdown(full_text, extensions=["fenced_code", "nl2br"])
        logging.info(full_text)

        # Передаём текст на шаблон
        return templates.TemplateResponse("agent/agent-instructions.html", {
            "request": request, "text_content": full_text, "html_content": full_html
        })
    




    class ShopAccess(BaseModel):
        access: bool

    @business_router.get("/business/agent/{agent_id}/shop-access")
    async def get_shop_access(agent_id: str = Path(...)):
        row = await db_conn.execute_query("""
            SELECT shop_access_get
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,))
        if not row:
            return {"access": False}
        
        return {"access": bool(row[0].get("shop_access_get"))}

    @business_router.put("/business/agent/{agent_id}/shop-access")
    async def set_shop_access(
        agent_id: str = Path(...),
        payload: ShopAccess = ...
    ):
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
            SET shop_access_get = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id))
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        return JSONResponse(content={"access": payload.access})

    @business_router.get("/business/agent/{agent_id}/calendar-access")
    async def get_shop_access(agent_id: str = Path(...)):
        row = await db_conn.execute_query("""
            SELECT calendar_access_get
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,))
        if not row:
            return {"access": False}
        
        return {"access": bool(row[0].get("calendar_access_get"))}

    @business_router.put("/business/agent/{agent_id}/calendar-access")
    async def set_shop_access(
        agent_id: str = Path(...),
        payload: ShopAccess = ...
    ):
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
            SET calendar_access_get = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id))
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        return JSONResponse(content={"access": payload.access})