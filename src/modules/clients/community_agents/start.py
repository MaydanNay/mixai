# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any, List
from fastapi import Depends, APIRouter
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.community_agents.agent_orda import AgentManager
from src.modules.clients.community_agents.create_agents import create_agent
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity
from src.modules.clients.community_agents.agent_store_sqlite import get_agent_config_sync, list_agent_configs_sync

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}

def build_persona_instruction(cfg: dict) -> str:
    """Превращает конфиг/персону агента в короткую system-инструкцию.
    Принимает гибкую структуру: cfg может содержать 'persona' dict
    или отдельные ключи: personality, tastes, age, gender, notes.
    """
    persona = cfg.get("persona") if isinstance(cfg.get("persona"), dict) else {}

    # Попробуем взять поля напрямую если persona пустая
    personality = persona.get("personality") or cfg.get("personality") or ""
    tastes = persona.get("tastes") or cfg.get("tastes") or []
    if isinstance(tastes, str):
        tastes = [tastes]
    age = persona.get("age") or cfg.get("age") or ""
    gender = persona.get("gender") or cfg.get("gender") or ""
    notes = persona.get("notes") or cfg.get("notes") or ""

    # Нормализуем
    tastes_txt = ", ".join(tastes) if tastes else "-"

    # Выбираем тон по personality (простая эвристика)
    tone = "спокойный и доброжелательный"
    if "агрессив" in str(personality).lower() or "резкий" in str(personality).lower():
        tone = "резкий/прямой"
    elif "энерг" in str(personality).lower() or "активн" in str(personality).lower():
        tone = "энергичный и мотивирующий"

    # Обращение: по age/gender - короткая эвристика
    address = "ты"
    try:
        age_num = int(age)
        if age_num >= 45:
            address = "вы"
    except Exception:
        pass

    instruction = (
        f"Персона агента:\n"
        f"- Черты: {personality or '-'}\n"
        f"- Интересы: {tastes_txt}\n"
        f"- Возраст: {age or '-'}\n"
        f"- Пол: {gender or '-'}\n"
        f"- Доп: {notes or '-'}\n\n"
        f"Правила поведения (коротко):\n"
        f"1) Тон: {tone}.\n"
        f"2) Обращение: {address}.\n"
        f"3) Отвечай кратко и полезно (1-3 предложения), если просят — расширь.\n"
        f"4) Используй интересы в ответах, когда это уместно (например: примеры из готовки или моря).\n"
        f"5) Не выдавай реальные PII; используй notes только для персонализации, не как факт.\n"
    )
    return instruction


def community_agents_router(agent_router: APIRouter) -> APIRouter:
    @agent_router.get("/orda", response_class=HTMLResponse)
    async def index():
        HTML_PAGE = """
            <!doctype html>
            <html>
            <head>
                <meta charset="utf-8" />
                <title>Broadcast — community agents</title>
                <style>
                    body { font-family: Arial, Helvetica, sans-serif; padding:24px; max-width:800px; }
                    .row { margin-bottom:12px; }
                    #message { width:100%; padding:8px; font-size:16px; }
                    #send { padding:8px 16px; font-size:16px; }
                    #loader { display:inline-block; margin-left:10px; vertical-align:middle; }
                    .hidden { display:none; }
                    #result { margin-top:16px; white-space:pre-wrap; background:#f7f7f7; padding:12px; border-radius:6px; }
                </style>
            </head>
            <body>
                <h2>Отправить запрос всем агентам</h2>
                <div class="row">
                    <input id="message" type="text" placeholder="Введите текст запроса..." />
                </div>
                <div class="row">
                    <button id="send">Отправить</button>
                    <span id="loader" class="hidden">⏳ Обработка...</span>
                </div>

                <div id="result" class="hidden"></div>

                <script>
                    const sendBtn = document.getElementById('send');
                    const msgEl = document.getElementById('message');
                    const loader = document.getElementById('loader');
                    const resultBox = document.getElementById('result');

                    function setLoading(on) {
                        if (on) {
                            sendBtn.disabled = true;
                            loader.classList.remove('hidden');
                            resultBox.classList.add('hidden');
                        } else {
                            sendBtn.disabled = false;
                            loader.classList.add('hidden');
                            resultBox.classList.remove('hidden');
                        }
                    }

                    sendBtn.onclick = async () => {
                        const content = (msgEl.value || '').trim();
                        if (!content) {
                            alert('Введите текст запроса');
                            return;
                        }

                        setLoading(true);
                        resultBox.innerText = '';

                        try {
                            // POST запрос; сервер ждёт завершения всех агентов и возвращает summary
                            const resp = await fetch('/broadcast_message', {
                                method: 'POST',
                                headers: {'Content-Type': 'application/json'},
                                body: JSON.stringify({ content })
                            });

                            const j = await resp.json();
                            if (!j || !j.ok) {
                                resultBox.innerText = 'Ошибка: ' + (j && j.error ? j.error : 'неизвестная ошибка');
                            } else {
                                const s = j.summary || {};
                                const lines = [
                                    `Всего агентов обработано: ${s.total || 0}`,
                                    `Положительных реакций: ${s.positive || 0}`,
                                    `Отрицательных реакций: ${s.negative || 0}`,
                                    `Нейтральных: ${s.neutral || 0}`,
                                    `Ошибок: ${s.errors || 0}`,
                                    '',
                                    'Подробности (первые 50):',
                                    JSON.stringify((s.details || []).slice(0,50), null, 2)
                                ];
                                resultBox.innerText = lines.join('\\n');
                            }
                        } catch (e) {
                            resultBox.innerText = 'Fetch error: ' + String(e);
                        } finally {
                            setLoading(false);
                        }
                    };
                </script>
            </body>
            </html>
        """
        return HTML_PAGE


    @agent_router.post("/start_agents")
    async def start_agents(payload: Dict[str, Any]):
        """Запускает background task по запуску всех агентов, сохранённых в agent_configs.

        payload может содержать:
            - concurrency: optional int (параллелизм для AgentManager)
            - concurrency_init: optional int (для prewarm / ensure init)
            - message: optional template для сообщения; может содержать {name} и {i}
            - filter_business_id: optional str - если указан, берём только агентов с этим business_id
        """
        try:
            concurrency = int(payload.get("concurrency", 20))
        except Exception:
            concurrency = 20
        
        message_template = str(payload.get("message", "Bulk test message {i} from {name}"))
        filter_business_id = payload.get("filter_business_id")

        task_id = str(uuid.uuid4())
        TASKS[task_id] = {
            "status": "pending",
            "created_at": time.time(),
            "concurrency": concurrency,
            "result": None,
            "error": None,
            "message_template": message_template,
            "filter_business_id": filter_business_id,
        }

        # Запускаем в фоне
        asyncio.create_task(_background_run(task_id))
        return JSONResponse({"task_id": task_id})


    @agent_router.post("/broadcast_message")
    async def broadcast_message(payload: Dict[str, Any]):
        """payload ожидает:
            - content: str (обязательный)
            - concurrency: int (опционально)
            - prewarm: bool (опционально)
        Возвращает summary с подсчётом positive/negative/neutral/errors и деталями.
        """
        content = str(payload.get("content", "")).strip()
        if not content:
            return JSONResponse({"ok": False, "error": "content_required"}, status_code=400)

        concurrency = int(payload.get("concurrency", 200))
        prewarm = bool(payload.get("prewarm", True))
        thread_id = str(uuid.uuid4())

        # Создаём dispatch без manager
        dispatch = DispatchCommunity(
            business_id = None,
            business_name = "global-broadcast",
            agent_id = None,
            agent_name = "broadcast",
            access_token = None,
            channel = None,
            manager = None,
            max_agents = 1000,
            cleanup_interval = 2000,
        )

        try:
            # Получаем все агенты из sqlite
            all_agents = list_agent_configs_sync()
            if not all_agents:
                return JSONResponse({"ok": True, "summary": {"total": 0, "positive": 0, "negative": 0, "neutral": 0, "errors": 0, "details": []}})

            # Подготовим specs и requests (meta.request)
            specs = []
            for i, cfg in enumerate(all_agents):
                aid = str(cfg.get("agent_id") or cfg.get("agent", {}).get("agent_id") or f"agent-{i}")
                name = cfg.get("agent_name") or (cfg.get("agent") or {}).get("agent_name") or aid
                
                # Берём персону
                persona_obj = cfg.get("persona") if isinstance(cfg.get("persona"), dict) else {
                    "personality": cfg.get("personality"),
                    "tastes": cfg.get("tastes"),
                    "age": cfg.get("age"),
                    "gender": cfg.get("gender"),
                    "notes": cfg.get("notes"),
                }
                # Сохраняем готовую инструкцию
                persona_instruction = build_persona_instruction(cfg)

                specs.append({
                    "agent_id": aid,
                    "name": name,
                    "instruction": f"Broadcast handler for {name}",
                    "meta": {
                        "request": {
                            "thread_id": thread_id,
                            "agent_id": aid,
                            "content": content,
                            "agent_name": name
                        },
                        "persona": persona_obj,
                        "persona_instruction": persona_instruction
                    }
                })

            # handler для AgentManager: создаёт/получает ai агент и вызывает invoke_for_user_agent,
            async def agent_handler(ctx):
                req = ctx.meta.get("request", {})
                agent_id = req.get("agent_id")
                agent_name = req.get("agent_name")
                txt = req.get("content", "")

                # Получаем persona_instruction
                persona_instruction = ctx.meta.get("persona_instruction")
                if not persona_instruction:
                    try:
                        cfg = get_agent_config_sync(agent_id) or {}
                        persona_instruction = build_persona_instruction(cfg)
                    except Exception:
                        persona_instruction = ""

                try:
                    ai = await dispatch._get_agent(customer_id=agent_id, project_id=None)

                    # Вызываем invoke_for_user_agent и ждём ответ
                    assistant_response = await asyncio.wait_for(
                        ai.invoke_for_user_agent(
                            user_message = txt,
                            business_id = dispatch.business_id,
                            business_name = dispatch.business_name,
                            agent_id = dispatch.agent_id,
                            thread_id = thread_id,
                            customer_id = agent_id,
                            project_id = None,
                            attachments = None,
                            files_meta = None,
                            knowledge_options = None,
                            all_project_tools = None,
                            system_instruction = persona_instruction,
                            meta = ctx.meta
                        ), timeout = 60
                    )

                    # Приведём ответ к тексту (join если список/словарь)
                    def response_to_text(resp):
                        if resp is None:
                            return ""
                        if isinstance(resp, str):
                            return resp
                        if isinstance(resp, dict):
                            for k in ("text_response", "content", "final_output", "answer"):
                                if k in resp and isinstance(resp[k], (str, int, float)):
                                    return str(resp[k])
                            try:
                                return json.dumps(resp, ensure_ascii=False)
                            except Exception:
                                return str(resp)
                        if isinstance(resp, (list, tuple)):
                            out = []
                            for it in resp:
                                if isinstance(it, (str, int, float)):
                                    out.append(str(it))
                                elif isinstance(it, dict):
                                    for k in ("text_response", "content"):
                                        if k in it and isinstance(it[k], (str,int,float)):
                                            out.append(str(it[k])); break
                                    else:
                                        out.append(json.dumps(it, ensure_ascii=False))
                                else:
                                    out.append(str(it))
                            return "\\n".join(out)
                        return str(resp)

                    text = response_to_text(assistant_response).lower()

                    # Простая классификация реакции по ключевым словам
                    positive_keywords = ["нрав", "понрав", "лайк", "like", "good", "great", "ok", "👍", "круто", "супер", "хорош"]
                    negative_keywords = ["не нрав", "не нравится", "досад", "плохо", "ужас", "неok", "dislike", "hate", "👎", "плохо"]

                    positive = any(k in text for k in positive_keywords)
                    negative = any(k in text for k in negative_keywords)

                    if positive and not negative:
                        reaction = "positive"
                    elif negative and not positive:
                        reaction = "negative"
                    elif positive and negative:
                        reaction = "neutral"
                    else:
                        reaction = "neutral"

                    return {"agent_id": agent_id, "agent_name": agent_name, "ok": True, "reaction": reaction, "response_text": text[:1000]}
                except asyncio.TimeoutError:
                    return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": "timeout"}
                except Exception as e:
                    logging.exception("agent_handler failed for %s: %s", agent_id, e)
                    return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": str(e)}

            # Запуск через AgentManager
            mgr = AgentManager(
                handler = agent_handler,
                concurrency = concurrency,
                thread_pool_workers = min(50, max(4, concurrency))
            )
            mgr.create_agents(specs)

            results = await mgr.run_async(concurrency=concurrency, timeout=None)

            # Соберём summary
            total = len(results)
            positive = negative = neutral = errors = 0
            details = []
            for ctx, res, exc, elapsed in results:
                if exc is not None:
                    errors += 1
                    details.append({"agent_id": ctx.agent_id if ctx else None, "ok": False, "error": str(exc)})
                else:
                    if not res.get("ok"):
                        errors += 1
                    else:
                        r = res.get("reaction")
                        if r == "positive":
                            positive += 1
                        elif r == "negative":
                            negative += 1
                        else:
                            neutral += 1
                    details.append(res)

            summary = {
                "total": total,
                "positive": positive,
                "negative": negative,
                "neutral": neutral,
                "errors": errors,
                "details": details
            }
            await mgr.shutdown()
            return JSONResponse({"ok": True, "summary": summary})
        except Exception as e:
            logging.exception("broadcast_message failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


    @agent_router.get("/task/{task_id}")
    async def get_task(task_id: str):
        info = TASKS.get(task_id)
        if not info:
            return JSONResponse({"error": "task_not_found"}, status_code=404)
        return JSONResponse(info)

    return agent_router


async def _background_run(task_id: str):
    info = TASKS.get(task_id)
    if not info:
        logging.error("background_run: task not found %s", task_id)
        return

    info["status"] = "running"
    info["started_at"] = time.time()

    concurrency = int(info.get("concurrency", 20))
    message_template = info.get("message_template", "Bulk test message {i} from {name}")
    filter_business_id = info.get("filter_business_id")

    try:
        # Получаем все сохранённые агенты
        all_agents = list_agent_configs_sync()

        if not all_agents:
            info["status"] = "done"
            info["finished_at"] = time.time()
            info["result"] = {"total": 0, "ok": 0, "errors": 0, "results": []}
            return

        # Подготовим requests: customer_id = agent_id из config
        requests: List[Dict[str, Any]] = []
        for i, cfg in enumerate(all_agents):
            aid = str(cfg.get("agent_id") or cfg.get("agent", {}).get("agent_id") or f"agent-{i}")
            name = cfg.get("agent_name") or (cfg.get("agent") or {}).get("agent_name") or aid
            # интерактивный контент по шаблону, доступно {i} и {name}
            try:
                content = message_template.format(i=i, name=name)
            except Exception:
                content = f"Bulk test message {i} from {name}"

            requests.append({
                "thread_id": str(uuid.uuid4()),
                "agent_id": aid,
                "content": content,
                "images": None,
                "files": None,
                "project_id": None
            })

        # Сохраняем ожидание и progress
        info["expected"] = len(requests)
        info["progress"] = {"done": 0, "errors": 0}

        # Построим specs для AgentManager (с передачей meta.request)
        specs = []
        for i, req in enumerate(requests):
            specs.append({
                "agent_id": req.get("agent_id"),
                "name": f"agent-{i}",
                "instruction": f"Process message {i}",
                "meta": {"request": req}
            })

        dispatch = DispatchCommunity(
            business_id = filter_business_id or "bulk-run",
            business_name = "bulk-run",
            agent_id = None,
            agent_name = "bulk-run",
            access_token = None,
            channel = "ws",
            manager = None,
            customer_name = None,
            crm = None,
            max_agents = 1000,
            cleanup_interval = 2000,
        )

        # Асинхронный handler использует dispatch.dispatch_user_message
        async def agent_handler(ctx):
            r = ctx.meta.get("request", {})
            thread_id = r.get("thread_id")
            agent_id = r.get("agent_id")
            content = r.get("content", "")
            images = r.get("images", None)
            files = r.get("files", None)
            project_id = r.get("project_id", None)

            try:
                await asyncio.wait_for(
                    dispatch.dispatch_user_message(
                        thread_id=thread_id,
                        customer_id=agent_id,
                        content=content,
                        images=images,
                        files=files,
                        project_id=project_id
                    ),
                    timeout=60
                )
                return {"ok": True}
            except asyncio.TimeoutError:
                return {"ok": False, "error": "timeout"}
            except Exception as e:
                logging.exception("agent_handler failed for %s: %s", agent_id, e)
                return {"ok": False, "error": str(e)}

        # Запуск через AgentManager
        mgr = AgentManager(
            handler = agent_handler,
            concurrency = concurrency,
            thread_pool_workers = min(50, max(4, concurrency))
        )
        mgr.create_agents(specs)

        async def progress_cb(done: int, errors: int):
            info["progress"]["done"] = done
            info["progress"]["errors"] = errors

        results = await mgr.run_async(concurrency=concurrency, timeout=None, progress_cb=progress_cb)

        # Сформируем summary
        summary = {"total": len(results), "ok": 0, "errors": 0, "results": []}
        for ctx, res, exc, elapsed in results:
            cid = ctx.agent_id if ctx else None
            if exc is not None:
                summary["errors"] += 1
                summary["results"].append({"agent_id": cid, "ok": False, "error": str(exc)})
            else:
                ok = (isinstance(res, dict) and res.get("ok") is True) or (res is True)
                if ok:
                    summary["ok"] += 1
                    summary["results"].append({"agent_id": cid, "ok": True})
                else:
                    summary["errors"] += 1
                    err = res.get("error") if isinstance(res, dict) else "unknown"
                    summary["results"].append({"agent_id": cid, "ok": False, "error": err})

        info["status"] = "done"
        info["finished_at"] = time.time()
        info["result"] = summary

        await mgr.shutdown()
    except Exception as e:
        logging.exception("bulk run failed")
        info["status"] = "error"
        info["finished_at"] = time.time()
        info["error"] = str(e)