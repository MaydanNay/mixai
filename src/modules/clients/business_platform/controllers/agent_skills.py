import asyncio
import os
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

# Вверху файла (добавьте импорт)
import tempfile
from fastapi import File, UploadFile, BackgroundTasks
from pathlib import Path

# импортируем ваш парсер и функцию отправки (подправьте путь, если нужно)
from src.modules.bots.utils.parse_file import parse_document
from src.modules.auth.whatsapp.whatsapp import send_whatsapp_message

# регулярка для извлечения номеров (гибкая)
PHONE_FIND_RE = re.compile(r'(\+?\d[\d\-\s\(\)]{6,}\d)')

def extract_phones_from_text(text: str) -> list:
    if not text:
        return []
    found = PHONE_FIND_RE.findall(text)
    normalized = []
    for raw in found:
        s = re.sub(r'[^\d+]', '', raw or '')
        if s.startswith('00'):
            s = '+' + s[2:]
        if not s.startswith('+'):
            # если длина >=8, добавляем +
            if len(s) >= 8:
                s = '+' + s
        # простая валидация длины
        if len(re.sub(r'\D', '', s)) >= 8 and len(re.sub(r'\D', '', s)) <= 15:
            normalized.append(s)
    # dedupe and keep order
    return list(dict.fromkeys(normalized))


# async версия парсинга загруженного файла
async def parse_contacts_from_upload(upload: UploadFile) -> list:
    """
    Возвращает список строк (сырой телефон) извлеченных из файла.
    Для xlsx/csv — специализированный парсинг; иначе — используем parse_document.
    """
    if not upload:
        return []

    filename = upload.filename or ""
    lower = filename.lower()
    data = []

    try:
        content = await upload.read()  # <<< важно: await
    except Exception:
        content = None

    if not content:
        return []

    if lower.endswith('.csv'):
        import csv, io
        txt = content.decode('utf-8', errors='ignore')
        reader = csv.reader(io.StringIO(txt))
        for row in reader:
            for cell in row:
                if cell and re.search(r'\d', str(cell)):
                    data.append(str(cell).strip())
        return data

    if lower.endswith('.xlsx') or lower.endswith('.xls'):
        try:
            import openpyxl, io
            wb = openpyxl.load_workbook(filename=io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
            if rows:
                headers = rows[0]
                phone_idx = None
                for i, h in enumerate(headers):
                    if isinstance(h, str) and h.strip().lower() in ('phone','phone_number','telephone','tel','номер'):
                        phone_idx = i
                        break
                if phone_idx is not None:
                    for r in rows[1:]:
                        v = r[phone_idx] if phone_idx < len(r) else None
                        if v:
                            data.append(str(v))
                else:
                    for r in rows:
                        if r and r[0]:
                            data.append(str(r[0]))
            return data
        except Exception:
            # fallback to generic parser below
            pass

    # Для остальных типов: сохраняем временный файл и вызываем parse_document
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=Path(filename).suffix or '.tmp')
        tmp.write(content)
        tmp.flush()
        tmp.close()
        try:
            # parse_document — ваш мощный парсер для PDF/DOCX/HTML и т.д.
            text = parse_document(tmp.name)
            phones = extract_phones_from_text(text)
            return phones
        finally:
            try:
                os.unlink(tmp.name)
            except Exception:
                pass
    except Exception:
        # fallback: пробуем извлечь из текста raw bytes
        try:
            txt = content.decode('utf-8', errors='ignore')
            return extract_phones_from_text(txt)
        except Exception:
            return []


def agent_skills(agent_router: APIRouter, templates: Jinja2Templates):
    @agent_router.get("/business/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(
        request: Request, 
        agent_id: uuid.UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        """Управление навыками агента"""
        if not current_user or not current_user.get("business_id"):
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


    @agent_router.get("/business/agent/skills/new", response_class=HTMLResponse)
    async def get_agent_new_skills(request: Request, current_user: dict = Depends(get_current_entity)):
        """Управление навыками агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id и business_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        selected_tools = []
        selected_subagents = []
        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (
                business_id, agent_id, agent_tools, agent_subagents)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT ON CONSTRAINT agent_configs_business_agent_key
            DO UPDATE SET
                agent_tools = EXCLUDED.agent_tools,
                agent_subagents = EXCLUDED.agent_subagents;
        """, params=(business_id, agent_id, json.dumps(selected_tools), json.dumps(selected_subagents),), fetch=False)

        return templates.TemplateResponse("agent/agent-new-skills.html", {
            "request": request
        })
    

    @agent_router.get("/business/agent/mailing", response_class=HTMLResponse)
    async def get_waba_mailing(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = current_user.get("business_id")

        # rows = await db_conn.execute_query("""
        #     SELECT whatsapp_phone
        #     FROM services.whatsapp
        #     WHERE business_id = $1
        # """, (business_id,))
        # if not rows:
            # return HTMLResponse(content="whatsapp_phone не найден", status_code=404)

        return templates.TemplateResponse("agent/agent-mailing.html", {
            "request": request
        })
    


    @agent_router.post("/send_whatsapp_message")
    async def post_send_whatsapp_message(
        request: Request,
        background_tasks: BackgroundTasks,
        recipients: str = Form(None),
        message_template: str = Form(None),
        send_mode: str = Form("manual"),
        preview: str = Form(None),
        channel: str = Form("whatsapp"),
        phone_file: UploadFile = File(None),
        current_user: dict = Depends(get_current_entity)
    ):
        """
        Универсальный endpoint: принимает textarea и/или файл, использует parse_file для документов,
        парсит xlsx/csv отдельно, возвращает preview или запускает фоновую отправку.
        """
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"error":"Необходима авторизация как бизнес"}, status_code=403)
        business_id = current_user.get("business_id")
        business_name = current_user.get("business_name") or ""
        # phone_number_id (если есть) — можно хранить в current_user или запрашивать из БД
        phone_number_id = current_user.get("whatsapp_phone_id") or ""

        # Собираем номера из textarea
        phones_raw = []
        if recipients:
            for p in re.split(r'[,\n;]+', recipients):
                if p and p.strip():
                    phones_raw.append(p.strip())

        # Парсим файл
        if phone_file:
            try:
                parsed_from_file = await parse_contacts_from_upload(phone_file)
                phones_raw.extend(parsed_from_file)
            except Exception as e:
                logging.exception("Ошибка разбора загруженного файла: %s", e)

        # Нормализация номеров (простая)
        def normalize(raw):
            if not raw:
                return None
            s = re.sub(r'[^\d+]', '', str(raw)).strip()
            if s.startswith('00'):
                s = '+' + s[2:]
            if not s.startswith('+'):
                if len(s) >= 8:
                    s = '+' + s
            if re.match(r'^\+?\d{8,15}$', s):
                return s
            return None

        phones = []
        for r in phones_raw:
            n = normalize(r)
            if n:
                phones.append(n)
        phones = list(dict.fromkeys(phones))

        if not phones:
            return JSONResponse({"error":"Нет валидных номеров"}, status_code=400)

        # Формируем сообщения (подстановка)
        messages = []
        for ph in phones:
            contact = {"phone": ph, "first_name": "", "last_product": ""}
            try:
                msg = (message_template or "").format(
                    first_name=contact.get("first_name") or "",
                    last_product=contact.get("last_product") or "",
                    phone=contact.get("phone") or "",
                    business_name=business_name or ""
                )
            except Exception:
                # fallback simple replace
                msg = (message_template or "")
                msg = msg.replace("{first_name}", contact.get("first_name") or "")
                msg = msg.replace("{last_product}", contact.get("last_product") or "")
                msg = msg.replace("{phone}", contact.get("phone") or "")
                msg = msg.replace("{business_name}", business_name or "")
            messages.append({"phone": ph, "message": msg})

        # preview mode
        if preview:
            return JSONResponse({"preview": messages[:50]})

        # manual mode - send preview back to the UI so operator может нажать авто-отправку
        if send_mode == "manual":
            return JSONResponse({"preview": messages[:50], "count": len(messages)})

        # auto mode: branch by channel
        if send_mode == "auto":
            if channel == "whatsapp":
                # асинхронная функция отправки для одной пачки
                async def schedule_whatsapp_send_async(batch, business_id_local, phone_number_id_local):
                    for m in batch:
                        try:
                            # send_whatsapp_message — асинхронная функция из whatsapp.py
                            await send_whatsapp_message(str(business_id_local), phone_number_id_local, m["phone"], message=m["message"])
                        except Exception as e:
                            logging.exception("Ошибка при отправке сообщения на %s: %s", m.get("phone"), e)
                        # лёгкая пауза между сообщениями, чтобы не прорвать rate limits
                        await asyncio.sleep(0.05)

                # разбиваем на батчи
                batch_size = 100
                batches = [messages[i:i+batch_size] for i in range(0, len(messages), batch_size)]

                # создаём задачи в текущем loop'е
                tasks = []
                for b in batches:
                    task = asyncio.create_task(schedule_whatsapp_send_async(b, business_id, phone_number_id))
                    tasks.append(task)

                # НЕ ждём завершения — задачи выполнятся в фоне. В проде: заменить на очередь задач.
                request.session['success'] = f"Запущена авто-отправка WhatsApp для {len(messages)} контактов."
                return RedirectResponse(url="/business/agent/mailing", status_code=303)
            else:
                return JSONResponse({"error": f"Канал {channel} пока не поддерживается"}, status_code=400)


        return JSONResponse({"error":"Неизвестная комбинация параметров"}, status_code=400)
