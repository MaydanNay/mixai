# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from agents import Runner
from typing import Dict, Any, List
from fastapi import Depends, APIRouter
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.community_agents.agent_orda import AgentManager
from src.modules.clients.community_agents.create_agents import create_agent
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity
from src.modules.clients.community_agents.agent_store_sqlite import get_agent_config_sync

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}


HTML_PAGE = """
    <!doctype html>
    <html>
    <head>
        <meta charset="utf-8" />
        <title>
            Bulk run agents
        </title>
    </head>
    <body>
        <h2>Bulk run agents</h2>
        <div>
            <label>Number of agents: <input id="num" type="number" value="100" min="1" /></label>
            <label>Concurrency: <input id="concurrency" type="number" value="20" min="1" /></label>
            <!-- Добавлен текстовый ввод для шаблона сообщения -->
            <label>Message template: <input id="message" type="text" value="Bulk test message {i}" style="width:360px" /></label>
            <button id="start">Start</button>
        </div>
        <div style="margin-top:16px">
            <strong>Task:</strong> <span id="task">-</span>
        </div>
        <div style="margin-top:8px">
            <pre id="status">idle</pre>
        </div>

        <script>
            document.getElementById('start').onclick = async () => {
                const num = parseInt(document.getElementById('num').value || "100");
                const concurrency = parseInt(document.getElementById('concurrency').value || "20");
                const messageTemplate = document.getElementById('message').value || "Bulk test message {i}";

                const resp = await fetch('/start_agents', {
                    method: 'POST',
                    headers: {'Content-Type':'application/json'},
                    body: JSON.stringify({ num_agents: num, concurrency: concurrency, message: messageTemplate })
                });
                const j = await resp.json();
                const task_id = j.task_id;
                if (!task_id) {
                    document.getElementById('status').innerText = 'no task_id in response';
                    return;
                }
                document.getElementById('task').innerText = task_id;
                document.getElementById('status').innerText = 'started...';

                const poll = setInterval(async () => {
                    const r = await fetch('/task/' + task_id);
                    const s = await r.json();
                    document.getElementById('status').innerText = JSON.stringify(s, null, 2);
                    if (s.status === 'done' || s.status === 'error') clearInterval(poll);
                }, 1000);
            };
        </script>
    </body>
    </html>
"""

def community_agents_router(agent_router: APIRouter) -> APIRouter:
    @agent_router.post("/store/agents/create")
    async def create_agent_endpoint(payload: Dict[str, Any]) -> JSONResponse:
        """Ожидает json: { agent_id?, business_id, agent_name, agent_role }
        Если agent_id не передан, сгенерирует UUID на сервере.
        Возвращает JSON (create_agent возвращает JSON-string, парсим).
        """
        try:
            agent_id = str(payload.get("agent_id") or uuid.uuid4())
            business_id = payload.get("business_id")
            agent_name = payload.get("agent_name")
            agent_role = payload.get("agent_role")

            if not (business_id and agent_name and agent_role):
                return JSONResponse({"ok": False, "error": "business_id, agent_name and agent_role required"}, status_code=400)

            resp_text = create_agent(agent_id=agent_id, business_id=str(business_id), agent_name=str(agent_name), agent_role=str(agent_role))
            try:
                resp = json.loads(resp_text)
            except Exception:
                resp = {"ok": False, "error": "invalid response from create_agent", "raw": resp_text}

            # attach saved config if created
            if resp.get("ok"):
                saved = get_agent_config_sync(agent_id, business_id) or {}
                resp["agent_saved"] = saved

            return JSONResponse(resp)
        except Exception as e:
            logging.exception("create_agent_endpoint failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


    @agent_router.post("/agents/create_via_agent")
    async def create_agents_via_agent(payload: Dict[str, Any]):
        """payload:
        {
            "manager_agent_id": optional str, (agent that will call create_agent tool)
            "business_id": optional str,
            "agents": [ { "agent_id"?, "business_id"?, "agent_name", "agent_role" }, ... ],
            "concurrency": optional int
        }
        """
        try:
            manager_agent_id = str(payload.get("manager_agent_id") or uuid.uuid4())
            manager_business_id = payload.get("business_id") or str(uuid.uuid4())
            specs = payload.get("agents") or []
            if not isinstance(specs, list) or not specs:
                return JSONResponse({"ok": False, "error": "agents list required"}, status_code=400)
            concurrency = int(payload.get("concurrency") or 5)

            # Создаём управляющего агента (он уже зарегистрирован, tools include create_agent in AI_agents.agents_setup)
            manager = AI_agents(agent_id=manager_agent_id, business_id=manager_business_id, customer_id=None)
            try:
                await asyncio.wait_for(manager.ensure_initialized(), timeout=30)
            except Exception:
                logging.exception("manager.ensure_initialized failed")
                return JSONResponse({"ok": False, "error": "failed to initialize manager agent"}, status_code=500)

            sem = asyncio.Semaphore(concurrency)
            results = []

            async def _create_one(s):
                async with sem:
                    aid = str(s.get("agent_id") or uuid.uuid4())
                    bid = str(s.get("business_id") or manager_business_id)
                    name = str(s.get("agent_name", f"agent-{aid[:8]}"))
                    role = str(s.get("agent_role", "assistant"))

                    # Чёткая инструкция для агента чтобы он вызвал инструмент create_agent и вернул JSON
                    user_prompt = (
                        f"Вызови инструмент create_agent с параметрами: "
                        f"agent_id='{aid}', business_id='{bid}', agent_name='{name}', agent_role='{role}'. "
                        "Верни ТОЛЬКО JSON-строку результата инструмента."
                    )
                    try:
                        run_res = await Runner.run(manager.AI_agent, input=[{"role":"user","content": user_prompt}], context=manager.mcp_memory)
                        out = getattr(run_res, "final_output", None)
                        
                        # Попробуем распарсить JSON-строку, возвращённую инструментом
                        parsed = None
                        if isinstance(out, str):
                            try:
                                parsed = json.loads(out)
                            except Exception:
                                parsed = {"raw": out}
                        else:
                            parsed = out
                        return {"agent_id": aid, "ok": True, "result": parsed}
                    except Exception as e:
                        logging.exception("create via agent failed for %s", aid)
                        return {"agent_id": aid, "ok": False, "error": str(e)}

            tasks = [asyncio.create_task(_create_one(spec)) for spec in specs]
            if tasks:
                done = await asyncio.gather(*tasks, return_exceptions=True)
                for d in done:
                    if isinstance(d, Exception):
                        results.append({"ok": False, "error": str(d)})
                    else:
                        results.append(d)

            return JSONResponse({"ok": True, "created": len([r for r in results if r.get("ok")]), "results": results})
        except Exception as e:
            logging.exception("create_agents_via_agent failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


    @agent_router.get("/orda", response_class=HTMLResponse)
    async def index():
        return HTML_PAGE


    @agent_router.post("/start_agents")
    async def start_agents(payload: Dict[str, Any]):
        """Запускает background task по запуску N агентов"""
        # Генерация значений, если их нет в current_user
        business_id = str(uuid.uuid4())
        business_name = f"bulk-business-{business_id[:8]}"

        agent_id = str(uuid.uuid4())
        agent_name = f"agent-{agent_id[:8]}"

        try:
            num_agents = int(payload.get("num_agents", 100))
            concurrency = int(payload.get("concurrency", 20))
        except Exception:
            return JSONResponse({"error": "invalid_params"}, status_code=400)

        # Получаем шаблон сообщения (можно использовать {i} для индекса)
        message_template = str(payload.get("message", "Bulk test message {i}"))

        task_id = str(uuid.uuid4())
        TASKS[task_id] = {
            "status": "pending",
            "created_at": time.time(),
            "num_agents": num_agents,
            "concurrency": concurrency,
            "result": None,
            "error": None,
            "business_id": business_id,
            "business_name": business_name,
            "agent_id": agent_id,
            "agent_name": agent_name,
            "customer_name": f"bulk-cust",
        }

        # Запускаем в фоне
        asyncio.create_task(_background_run(task_id))
        TASKS[task_id]["message_template"] = message_template
        return JSONResponse({"task_id": task_id})


    @agent_router.get("/task/{task_id}")
    async def get_task(task_id: str):
        info = TASKS.get(task_id)
        if not info:
            return JSONResponse({"error": "task_not_found"}, status_code=404)
        return JSONResponse(info)

    return agent_router


async def _background_run(task_id: str):
    """Основная логика: формируем requests -> строим specs для AgentManager ->
    создаём AgentManager с async handler'ом, запускаем run_async и обновляем TASKS прогресс.
    """
    info = TASKS.get(task_id)
    if not info:
        logging.error("background_run: task not found %s", task_id)
        return

    info["status"] = "running"
    info["started_at"] = time.time()

    # Читаем конфигурацию
    business_id = info.get("business_id")
    business_name = info.get("business_name")
    agent_id = info.get("agent_id")
    agent_name = info.get("agent_name")
    customer_name = info.get("customer_name")
    num_agents = int(info.get("num_agents", 0))
    concurrency = int(info.get("concurrency", 0)) or 200
    per_request_timeout = int(info.get("per_request_timeout", 60))

    # Получаем сохранённый шаблон (если есть)
    message_template = info.get("message_template", "Bulk test message {i}")

    try:
        dispatch = DispatchCommunity(
            business_id = business_id,
            business_name = business_name,
            agent_id = agent_id,
            agent_name = agent_name,
            access_token = None,
            channel = "ws",
            manager = None,
            customer_name = customer_name,
            crm = None,
            max_agents = 1000,
            cleanup_interval = 2000,
        )

        # Build requests
        requests: List[Dict[str, Any]] = []
        for i in range(num_agents):
            # Заменяем {i} на индекс агента, если присутствует
            try:
                content = message_template.replace("{i}", str(i))
            except Exception:
                content = f"Bulk test message {i}"

            requests.append({
                "thread_id": str(uuid.uuid4()),
                "agent_id": f"bulk-cust-{i}",
                "content": content,
                "images": None,
                "files": None,
                "project_id": None
            })

        # Подготовим specs для AgentManager
        specs = []
        for i, req in enumerate(requests):
            specs.append({
                "agent_id": req.get("agent_id"),
                "name": f"agent-{i}",
                "instruction": f"Process message {i}",
                "meta": {"request": req}
            })

        # Сохраняем ожидание и progress
        info["expected"] = len(requests)
        info["progress"] = {"done": 0, "errors": 0}

        # Определяем async handler, который будет выполняться каждым агентом
        async def agent_handler(ctx):
            """ctx.meta['request'] содержит исходный req.
            Здесь вызываем dispatch.dispatch_user_message и возвращаем результат.
            """
            r = ctx.meta.get("request", {})
            thread_id = r.get("thread_id")
            agent_id = r.get("agent_id")
            content = r.get("content", "")
            images = r.get("images", None)
            files = r.get("files", None)
            project_id = r.get("project_id", None)

            try:
                # Внутренний timeout для одного invoke, чтобы не зависнуть
                await asyncio.wait_for(
                    dispatch.dispatch_user_message(
                        thread_id=thread_id,
                        customer_id=agent_id,
                        content=content,
                        images=images,
                        files=files,
                        project_id=project_id
                    ),
                    timeout=per_request_timeout
                )
                return {"ok": True}
            except asyncio.TimeoutError:
                return {"ok": False, "error": "timeout"}
            except Exception as e:
                logging.exception("agent_handler failed for %s: %s", agent_id, e)
                return {"ok": False, "error": str(e)}

        # Создаём AgentManager и запускаем
        mgr = AgentManager(
            handler = agent_handler, 
            concurrency = concurrency, 
            thread_pool_workers = 10
        )
        mgr.create_agents(specs)

        # progress callback
        async def progress_cb(done: int, errors: int):
            info["progress"]["done"] = done
            info["progress"]["errors"] = errors

        # Запуск - run_async вернёт список результатов
        results = await mgr.run_async(
            concurrency = concurrency, 
            timeout = None, 
            progress_cb = progress_cb
        )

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

        # Завершаем AgentManager
        await mgr.shutdown()
    except Exception as e:
        logging.exception("bulk run failed")
        info["status"] = "error"
        info["finished_at"] = time.time()
        info["error"] = str(e)
