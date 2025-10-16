# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any, List
from fastapi import Depends, APIRouter
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.dispatch_community import DispatchCommunity

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}
_GLOBAL_DISPATCH: DispatchCommunity | None = None

def get_global_dispatch() -> DispatchCommunity:
    global _GLOBAL_DISPATCH
    if _GLOBAL_DISPATCH is None:
        _GLOBAL_DISPATCH = DispatchCommunity(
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

        # Запуск фоновой очистки кэша агентов
        try:
            _GLOBAL_DISPATCH._cleanup_task = asyncio.create_task(_GLOBAL_DISPATCH.cleanup_community_agents())
        except Exception:
            logging.exception("Failed to start global cleanup task")
    return _GLOBAL_DISPATCH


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

                            let j = null;
                            const ct = resp.headers.get('content-type') || '';
                            if (ct.includes('application/json')) {
                                try {
                                    j = await resp.json();
                                } catch (e) {
                                    // invalid json despite header
                                    const text = await resp.text();
                                    resultBox.innerText = `Server returned invalid JSON (status ${resp.status}): ${text.slice(0,1000)}`;
                                    setLoading(false);
                                    return;
                                }
                            } else {
                                // not JSON — show body for debugging
                                const text = await resp.text();
                                resultBox.innerText = `Server returned non-JSON response (status ${resp.status}):\n\n${text.slice(0,2000)}`;
                                setLoading(false);
                                return;
                            }
                            if (!j || !j.ok) {
                                resultBox.innerText = 'Ошибка: ' + (j && j.error ? j.error : `status ${resp.status}`);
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
                                resultBox.innerText = lines.join('\n');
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

        concurrency = int(payload.get("concurrency", 30))
        prewarm = bool(payload.get("prewarm", True))
        thread_id = str(uuid.uuid4())

        # Создаём dispatch
        dispatch = get_global_dispatch()

        try:
            summary = await dispatch.broadcast_user_message(
                thread_id = thread_id,
                content = content,
                images = None,
                files = None,
                project_id = None,
                concurrency = concurrency,
                prewarm = prewarm,
                init_concurrency = int(payload.get("init_concurrency", 10)),
                per_request_timeout = int(payload.get("per_request_timeout", 60))
            )

            # summary.results теперь содержит списки словарей от dispatch_user_message
            total = summary.get("total", 0)
            positive = negative = neutral = errors = 0
            details = []

            for r in summary.get("results", []):
                if not r.get("ok"):
                    errors += 1
                    details.append({"agent_id": r.get("agent_id"), "ok": False, "error": r.get("error")})
                    continue

                reaction = r.get("reaction", "neutral")
                if reaction == "positive":
                    positive += 1
                elif reaction == "negative":
                    negative += 1
                else:
                    neutral += 1

                details.append({
                    "agent_id": r.get("agent_id"),
                    "agent_name": r.get("agent_name"),
                    "ok": True,
                    "reaction": reaction,
                    "response_text": (r.get("response_text") or "")[:1000]
                })

            out = {
                "total": total,
                "positive": positive,
                "negative": negative,
                "neutral": neutral,
                "errors": errors,
                "details": details
            }
            return JSONResponse({"ok": True, "summary": out})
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