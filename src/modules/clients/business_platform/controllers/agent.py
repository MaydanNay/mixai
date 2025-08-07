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
from src.modules.bots.agent_instructions import agent_instruction, get_business_product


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
                    business_id, agent_id, agent_role, agent_name, agent_style)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (business_id, agent_id)
                DO UPDATE SET
                    agent_role = EXCLUDED.agent_role,
                    agent_name = EXCLUDED.agent_name,
                    agent_style = EXCLUDED.agent_style;
            """, params=(business_id, agent_id, agent_role, agent_name, agent_style), fetch=False)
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
                SELECT agent_id FROM bots.agent_configs 
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id))
        except Exception as e:
            logging.error(f"Ошибка при проверке записи agent_configs для agent_id={agent_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        if not check:
            logging.error(f"Не удалось создать запись в bots.agent_configs для agent_id={agent_id}")
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        
        return RedirectResponse("/business/agent", status_code=303)


    @business_router.post("/business/agent/delete")
    async def delete_agent(
        request: Request,
        current_user: dict = Depends(get_current_entity)
    ):
        """Удалить AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = str(current_user["business_id"])
        agent_id = current_user.get("agent_id")
        if not agent_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)

        try:
            # Удаляем все данные агента в bot_configs
            await db_conn.execute_query("""
                DELETE FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, str(agent_id)), fetch=False)

            # Сбрасываем agent_id в роли бизнеса
            await db_conn.execute_query("""
                UPDATE role.businesses
                SET agent_id = NULL
                WHERE business_id = $1
            """, params=(business_id,), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при удалении AI-агента для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Не удалось удалить AI-агента")

        # Сообщение об успешном удалении
        request.session["success"] = "AI-агент успешно удалён"
        return RedirectResponse(url="/business/agent/create", status_code=303)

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
        rows = await db_conn.execute_query("""
            SELECT agent_role 
            FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)
        if rows:
            agent_role = rows[0].get("agent_role")

        return templates.TemplateResponse("agent/agent.html", {
            "request": request, "agent_id": agent_id, "agent_role": agent_role, "is_owner": is_owner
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
    





    @business_router.get("/business/agent/instructions", response_class=HTMLResponse)
    async def get_agent_instructions(request: Request, current_user: dict = Depends(get_current_entity)):
        """Инструкция AI-агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)

        rows = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)
        if not rows:
            cfg = {
                "agent_role": None,
                "agent_name": None,
                "agent_style": None,
                "agent_scripts": [],
                "agent_business_data": {}
            }
            instr_text = await agent_instruction(business_id, agent_id, cfg)
            await db_conn.execute_query("""
                INSERT INTO bots.agent_configs (
                    business_id, agent_id, agent_instructions)
                VALUES ($1, $2, $3)
            """, params=(business_id, agent_id, instr_text), fetch=False)
            scripts = []
        else:
            row = rows[0]
            raw_bd = row.get("agent_business_data") or "{}"
            try:
                bd = json.loads(raw_bd) if isinstance(raw_bd, str) else raw_bd
            except:
                bd = {}

            cfg = {
                "agent_role": row.get("agent_role"),
                "agent_name": row.get("agent_name"),
                "agent_style": row.get("agent_style"),
                "agent_scripts": row.get("agent_scripts") or [],
                "agent_business_data": bd,
            }
            instr_text = await agent_instruction(business_id, agent_id, cfg)
            await db_conn.execute_query("""
                UPDATE bots.agent_configs
                    SET agent_instructions = $3
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id, instr_text), fetch=False)

            # Вытаскиваем скрипты
            raw_scripts = row.get("agent_scripts") or []
            if isinstance(raw_scripts, str):
                try:
                    scripts = json.loads(raw_scripts)
                except Exception:
                    scripts = []
            else:
                scripts = raw_scripts

        # Формируем Markdown для скриптов
        scripts_md = ""
        scripts_md_lines = []
        if scripts:
            scripts_md_lines.append("## Скрипты AI‑агента")
            for step in scripts:
                title = step.get("title", "Без названия")
                scripts_md_lines.append(f"### {title}")

                # Ответы
                replies = step.get("replies", {})
                for kind, label in (("positive", "Позитивные"), ("negative", "Негативные")):
                    items = replies.get(kind, [])
                    if not items:
                        continue
                    scripts_md_lines.append(f"- **{label} ответы:**")
                    for r in items:
                        a_txt = r.get("agent", "").strip()
                        c_txt = r.get("client", "").strip()
                        scripts_md_lines.append(f"  - *Агент:* «{a_txt}»  \n    *Клиент:* «{c_txt}»")
            scripts_md = "\n".join(scripts_md_lines)

        # Собираем единый plain-text
        full_text = "\n\n".join(filter(None, [instr_text, scripts_md]))
        full_html = markdown.markdown(full_text, extensions=["fenced_code", "nl2br"])
        # logging.info(full_text)

        return templates.TemplateResponse("agent/agent-instructions.html", {
            "request": request, "text_content": full_text, "html_content": full_html
        })
    




    class ShopAccess(BaseModel):
        access: bool

    @business_router.get("/business/agent/{agent_id}/shop-access")
    async def get_shop_access(agent_id: str = Path(...)):
        row = await db_conn.execute_query("""
            SELECT is_access_get_shop
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,))
        if not row:
            return {"access": False}
        
        return {"access": bool(row[0].get("is_access_get_shop"))}

    @business_router.put("/business/agent/{agent_id}/shop-access")
    async def set_shop_access(
        agent_id: str = Path(...),
        payload: ShopAccess = ...
    ):
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
            SET is_access_get_shop = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id))
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        return JSONResponse(content={"access": payload.access})

    @business_router.get("/business/agent/{agent_id}/calendar-access")
    async def get_shop_access(agent_id: str = Path(...)):
        row = await db_conn.execute_query("""
            SELECT is_access_get_calendar
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,))
        if not row:
            return {"access": False}
        
        return {"access": bool(row[0].get("is_access_get_calendar"))}

    @business_router.put("/business/agent/{agent_id}/calendar-access")
    async def set_shop_access(
        agent_id: str = Path(...),
        payload: ShopAccess = ...
    ):
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
            SET is_access_get_calendar = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id))
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        
        return JSONResponse(content={"access": payload.access})