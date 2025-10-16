# src/modules/clients/community_agents/dispatch_community.py

import json
import time
import uuid
import logging
import asyncio
from uuid import UUID
from typing import Any, List
from collections import OrderedDict
from datetime import datetime, timezone

from src.modules.clients.community_agents.utils import detect_feedback
from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.web.controllers.metrics import AI_INVOKE_TIMEOUTS
from src.modules.bots.handler.handler_agent_response import assistant_response_handler
from src.modules.clients.community_agents.agent_store_db import list_agent_configs
from src.modules.clients.community_agents.agent_store_db import get_agent_config
from src.modules.clients.community_agents.instructions import build_persona_instruction, combine_instructions

# Лениво инициализируем клиенты — не делать вызов при импорте модуля
qdrant_client = None
openai_wrapper = None

def _get_qdrant_client():
    global qdrant_client
    if qdrant_client is None:
        try:
            from src.modules.qdrant.client import get_qdrant_client_from_request
            qdrant_client = get_qdrant_client_from_request()
        except Exception:
            qdrant_client = None
    return qdrant_client

def _get_openai_wrapper():
    global openai_wrapper
    if openai_wrapper is None:
        try:
            from src.modules.qdrant.client import get_openai_wrapper_from_request
            openai_wrapper = get_openai_wrapper_from_request()
        except Exception:
            openai_wrapper = None
    return openai_wrapper


async def build_system_instruction_for_customer(customer_id: str) -> tuple[str | None, dict | None]:
    """Возвращает (system_instruction, cfg).
    Если конфига нет или произошла ошибка — возвращает (None, None) или (None, cfg).
    """
    try:
        cfg = await get_agent_config(str(customer_id))
    except Exception:
        logging.exception("Failed to load agent config for %s", customer_id)
        cfg = None

    persona_meta = (cfg.get("persona") if isinstance(cfg, dict) else {}) or {}
    personal_instr = build_persona_instruction(persona_meta)
    system_instr = combine_instructions(personal_instr) if personal_instr else combine_instructions("")
    return system_instr, cfg



class DispatchCommunity():
    def __init__(self,
        business_id: str | UUID,
        business_name: str,
        agent_id: str = None,
        agent_name: str = None,
        access_token: str = None, 
        channel: str = None, 
        manager: str = None, 
        customer_name: str = None, 
        phone_number_id: str = None,
        crm: str = None, 
        max_agents: int = 1000,
        cleanup_interval: int = 1800,

        test_mode: bool = False,
        project_id = None,
        thread_id = None
    ):
        self.business_id = business_id
        self.business_name = business_name
        self.agent_id = agent_id
        self.access_token = access_token
        self.crm = crm
        self.channel = channel
        self.manager = manager
        self.customer_name = customer_name
        self.agent_name = agent_name
        self.phone_number_id = phone_number_id

        # Кэш агентов по customer_id
        self._agents: OrderedDict[str, Any] = OrderedDict()
        self._last_used = {}
        self.max_agents = max_agents
        self._agents_lock = asyncio.Lock()
        self.cleanup_interval = cleanup_interval

        self.test_mode = test_mode
        self.project_id = project_id
        self.thread_id = thread_id

    async def cleanup_community_agents(self):
        while True:
            await asyncio.sleep(60)
            current_time = time.time()
            to_remove = [
                cid for cid, last in self._last_used.items()
                if current_time - last > self.cleanup_interval
            ]

            for cid in to_remove:
                agent = self._agents.get(cid)
                if agent:
                    try:
                        stop_coro = None
                        for name in ("stop", "shutdown", "close"):
                            if hasattr(agent, name):
                                maybe = getattr(agent, name)
                                if asyncio.iscoroutinefunction(maybe):
                                    stop_coro = maybe()
                                    break
                                else:
                                    logging.warning("cleanup: found non-async %s on agent %s; ignoring (sync paths removed)", name, cid)
                                    stop_coro = None
                                    break
                        if stop_coro:
                            asyncio.create_task(stop_coro)
                    except Exception:
                        logging.exception("Failed to schedule agent cleanup")
                self._agents.pop(cid, None)
                self._last_used.pop(cid, None)
                logging.info(f"Удалён агент для {cid} из-за неактивности")


    async def _prewarm_agents(self, customer_ids: list, init_concurrency: int = 10, init_timeout: float = 30.0):
        """Прогрев: создаём/инициализируем агентов для customer_id параллельно, но с ограничением init_concurrency.
        Minimize spike при массовой инициализации компонентов (OpenAI clients, qdrant и т.п.).
        """
        sem = asyncio.Semaphore(init_concurrency)
        async def _init_one(cid):
            async with sem:
                try:
                    system_instr, cfg = await build_system_instruction_for_customer(cid)

                    agent = await self._get_agent(customer_id=cid, project_id=None)
                    try:
                        await asyncio.wait_for(agent.ensure_initialized(all_project_tools=None, system_instruction=system_instr), timeout=init_timeout)
                    except Exception:
                        logging.exception("prewarm: ensure_initialized failed for %s", cid)
                except Exception:
                    logging.exception("prewarm: failed creating/initializing agent for %s", cid)

        tasks = [asyncio.create_task(_init_one(cid)) for cid in set(filter(None, customer_ids))]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


    async def bulk_dispatch_messages(self,
        requests: list,
        concurrency: int = 30,
        prewarm: bool = True,
        init_concurrency: int = 10,
        per_request_timeout: int = 60
    ):
        if not isinstance(requests, (list, tuple)):
            raise ValueError("requests must be a list")

        total = len(requests)
        summary = {"total": total, "ok": 0, "errors": 0, "results": []}

        # Prewarm agents
        if prewarm:
            customer_ids = [r.get("customer_id") for r in requests if r.get("customer_id")]
            try:
                await self._prewarm_agents(customer_ids, init_concurrency=init_concurrency)
            except Exception:
                logging.exception("bulk_dispatch: prewarm failed; continuing")

        sem = asyncio.Semaphore(concurrency)
        async def _worker(req):
            async with sem:
                thread_id = req.get("thread_id")
                customer_id = req.get("customer_id")
                content = req.get("content", "")
                images = req.get("images", None)
                files = req.get("files", None)
                project_id = req.get("project_id", None)

                try:
                    meta = req.get("meta") or {}
                    coro = self.dispatch_user_message(
                        thread_id = thread_id,
                        customer_id = customer_id,
                        content = content,
                        images = images,
                        files = files,
                        project_id = project_id,
                        meta = meta
                    )
                    res = await asyncio.wait_for(coro, timeout=per_request_timeout)
                    logging.info("bulk_dispatch: success for customer=%s", customer_id)
                    return res
                except asyncio.TimeoutError:
                    logging.error("bulk_dispatch: timeout for customer=%s", customer_id)
                    return {"agent_id": customer_id, "ok": False, "error": "timeout"}
                except Exception as e:
                    logging.exception("bulk_dispatch: error for customer=%s", customer_id)
                    return {"agent_id": customer_id, "ok": False, "error": str(e)}

        # Worker-safe queue approach
        q: asyncio.Queue = asyncio.Queue()
        for req in requests:
            await q.put(req)

        results = []
        results_lock = asyncio.Lock()

        async def worker():
            while True:
                try:
                    req = await q.get()
                except asyncio.CancelledError:
                    break
                try:
                    res = await _worker(req)
                    async with results_lock:
                        results.append(res)
                finally:
                    q.task_done()

        workers = [asyncio.create_task(worker()) for _ in range(max(1, concurrency))]
        await q.join()
        for w in workers:
            w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

        for r in results:
            if isinstance(r, Exception):
                summary["errors"] += 1
                summary["results"].append({"ok": False, "error": str(r)})
            else:
                if r.get("ok"):
                    summary["ok"] += 1
                else:
                    summary["errors"] += 1
                summary["results"].append(r)

        return summary


    async def broadcast_user_message(self,
        thread_id: str | UUID,
        content: str,
        images: List[str] = None,
        files: List[str] = None,
        project_id: str | UUID = None,
        concurrency: int = 30,
        prewarm: bool = True,
        init_concurrency: int = 10,
        per_request_timeout: int = 60,
        target_mode: bool = False,
    ) -> dict:
        """Запускает обработку `content` параллельно на всех агентах,
        которые сохранены в agent_configs.

        Возвращает summary аналогично bulk_dispatch_messages.
        """
        # Загружаем все конфиги агентов
        try:
            all_agents = await list_agent_configs()
        except Exception:
            logging.exception("broadcast_user_message: failed to load agent configs")
            all_agents = []

        # Построим requests: customer_id = agent_id из config
        requests = []
        for i, cfg in enumerate(all_agents):
            aid = str(cfg.get("agent_id") or cfg.get("agent", {}).get("agent_id") or f"agent-{i}")
            name = cfg.get("agent_name") or (cfg.get("agent") or {}).get("agent_name") or aid
            
            _, feedback = detect_feedback(content)

            requests.append({
                "thread_id": str(thread_id) if thread_id else str(uuid.uuid4()),
                "customer_id": aid,
                "content": content,
                "images": images,
                "files": files,
                "project_id": project_id,
                "meta": {"agent_name": name, "from_broadcast": True, "feedback": feedback, "target_mode": bool(target_mode)}
            })

        summary  = await self.bulk_dispatch_messages(
            requests = requests,
            concurrency = concurrency,
            prewarm = prewarm,
            init_concurrency = init_concurrency,
            per_request_timeout = per_request_timeout
        )

        # Aggregate reactions from results into counts
        results = summary.get("results", [])
        counts = {"total": len(results), "positive": 0, "negative": 0, "neutral": 0, "errors": 0}
        details = []
        for r in results:
            # r должен быть dict, который мы возвращаем в dispatch_user_message
            if not isinstance(r, dict):
                counts["errors"] += 1
                details.append({"ok": False, "raw": str(r)})
                continue
            reaction = (r.get("reaction") or "").lower() if r.get("reaction") else ""
            if reaction in ("like", "positive", "positive_reaction", "positive"):
                counts["positive"] += 1
            elif reaction in ("dislike", "negative"):
                counts["negative"] += 1
            elif reaction in ("neutral", ""):
                counts["neutral"] += 1
            if not r.get("ok"):
                counts["errors"] += 1
            details.append(r)

        return {"summary": {**counts}, "details": details}


    async def _get_agent(self, 
        customer_id: str | None = None, 
        project_id: str | None = None,
    ):
        """Возвращает существующего агента из кэша 
        или создаёт новый для customer_id.
        """
        # Формируем ключ
        key_customer = str(customer_id)
        if project_id:
            key = f"{key_customer}::proj::{str(project_id)}"
        else:
            key = key_customer

        self._last_used[key] = time.time()
        async with self._agents_lock:
            if key in self._agents:
                self._agents.move_to_end(key)
                self._last_used[key] = time.time()
                logging.info(f"Используется кешированный агент для {key}, id={id(self._agents[key])}")
                return self._agents[key]

            # Если кэш переполнен - выпиливаем LRU
            if len(self._agents) >= self.max_agents:
                evicted_key, evicted_agent = self._agents.popitem(last=False)
                self._last_used.pop(evicted_key, None)

                try:
                    stop_coro = None
                    for name in ("stop", "shutdown", "close"):
                        if hasattr(evicted_agent, name):
                            maybe = getattr(evicted_agent, name)
                            if asyncio.iscoroutinefunction(maybe):
                                stop_coro = maybe()
                                break
                            else:
                                logging.warning("evict: found non-async %s on agent %s; ignoring", name, evicted_key)
                                stop_coro = None
                                break
                    if stop_coro:
                        asyncio.create_task(stop_coro)
                except Exception:
                    logging.exception("Failed to schedule evicted agent cleanup")

            # Создаём новый агент и кладём в OrderedDict
            agent = AI_agents(
                agent_id = customer_id if customer_id is not None else self.agent_id,
                access_token = self.access_token,
                customer_id = customer_id,
                crm = self.crm,
                channel = self.channel,
                customer_name = self.customer_name,
                business_id = (str(self.business_id) if self.business_id is not None else None),
            )
            self._agents[key] = agent
            self._last_used[key] = time.time()
            logging.info(f"Создан новый агент для {key}, id={id(agent)} - agents_in_cache={len(self._agents)}")
            return agent
    

    async def dispatch_user_message(self, 
        thread_id: str | UUID,
        customer_id: str, 
        content: str, 
        images: List[str] = None, 
        files: List[str] = None,
        project_id: str | UUID = None,
        meta: dict | None = None,
        invoke_timeout: float | None = None,
    ):
        """Отправляет ответ AI-агента пользователю
        session_id определяет, какой экземпляр агента использовать.
        """
        # Создаем или получаем агента из кэша
        ai = await self._get_agent(customer_id, project_id)
        logging.info(f"Всего агентов в кеше: {len(self._agents)}")

        # Сформируем system_instruction из конфига агента (если есть)
        try:
            system_instr, cfg = (None, None)
            if customer_id:
                system_instr, cfg = await build_system_instruction_for_customer(customer_id)

            agent_name = (cfg.get("agent_name") if isinstance(cfg, dict) else None) or str(customer_id)
        except Exception:
            logging.exception("Failed to build system_instruction; falling back to empty")
            system_instr = None
            agent_name = str(customer_id)

        meta = meta or {}
        target_mode = bool(meta.get("target_mode"))
        if target_mode:
            override_prompt = (
                "Внимание: сейчас вам нужно НЕ улучшать текст и не давать советы. "
                "Вместо этого отреагируй как обычный человек (от первого лица) на представленный рекламный текст / идею. "
                "Верни ТОЛЬКО JSON-объект с двумя полями: "
                "\"reaction\" — одно из 'like', 'dislike' или 'neutral'; "
                "\"comment\" — короткая причина (1-2 предложения), почему тебе понравилось/не понравилось/нейтрально. "
                "Никаких лишних пояснений и текста — только JSON."
            )
            if system_instr:
                system_instr = f"{system_instr}\n\n{override_prompt}"
            else:
                system_instr = override_prompt

        try:
            coro = ai.invoke_for_user_agent(
                user_message = content,
                business_id = self.business_id,
                business_name = self.business_name,
                agent_id = self.agent_id,
                thread_id = thread_id,
                customer_id = customer_id,
                project_id = project_id,
                attachments = images,
                files_meta = files,
                system_instruction = system_instr,
            )

            if invoke_timeout is not None:
                assistant_response = await asyncio.wait_for(coro, timeout=invoke_timeout)
            else:
                assistant_response = await coro

            if target_mode:
                reaction = None
                comment = None
                # try parse JSON from agent
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        reaction = (parsed.get("reaction") or parsed.get("reaction_text") or "").strip().lower()
                        comment = parsed.get("comment") or parsed.get("reason") or parsed.get("explanation") or ""
                except Exception:
                    parsed = None

                # fallback: если JSON не вернулся — попробуем детектировать ключевые слова и взять весь текст как комментарий
                if not reaction:
                    # use detect_feedback heuristic on assistant text to guess reaction
                    rkind, _ = detect_feedback(text)
                    if rkind == "positive":
                        reaction = "like"
                    elif rkind == "negative":
                        reaction = "dislike"
                    else:
                        reaction = "neutral"
                    # comment = whole assistant text if nothing more explicit
                    comment = text.strip()

                # подготовим ответный объект и отправим/вернём
                result = {
                    "agent_id": customer_id,
                    "agent_name": agent_name,
                    "ok": True,
                    "reaction": reaction,
                    "comment": comment,
                    "raw_response": text[:4000]
                }

                # Отправка в WS: включим reaction и comment в payload message
                if self.channel in ("ws", "ws_test"):
                    try:
                        await self.manager.send_agent_message(
                            agent_id = str(self.agent_id),
                            payload = {
                                "type": "ai_response",
                                "project_id": str(project_id) if project_id else None,
                                "thread_id": str(thread_id) if thread_id else None,
                                "message": {
                                    "text_response": comment or "",
                                    "attachments": [],
                                    "reaction": reaction
                                },
                                "created_at": datetime.now(timezone.utc).isoformat()
                            }
                        )
                    except Exception:
                        logging.exception("Dispatch: manager.send_agent_message failed for target_mode %s", customer_id)

                return result

        except asyncio.TimeoutError:
            logging.error("AI invoke timed out for agent=%s customer=%s", self.agent_id, customer_id)
            
            try:
                AI_INVOKE_TIMEOUTS.inc()
            except Exception:
                logging.exception("Failed to inc AI_INVOKE_TIMEOUTS")
            
            # Отправка fallback клиенту
            try:
                fallback_text = "Извините, временные проблемы с ассистентом - попробуйте чуть позже."
                if self.channel in ("ws", "ws_test") and self.manager:
                    await self.manager.send_agent_message(
                        agent_id = str(self.agent_id),
                        payload = {
                            "type": "ai_response",
                            "message": {"text_response": fallback_text, "attachments": []},
                            "created_at": datetime.now(timezone.utc).isoformat(),
                            "thread_id": str(thread_id) if thread_id else None,
                            "project_id": str(project_id) if project_id else None
                        }
                    )
            except Exception:
                logging.exception("Failed to send fallback message on timeout for %s", customer_id)
            return {"agent_id": customer_id, "agent_name": agent_name, "ok": False, "error": "timeout"}

        except Exception as e:
            logging.exception("Error invoking agent for customer %s: %s", customer_id, e)
            
            # отправляем fallback, затем возвращаем ошибку
            try:
                fallback_text = "Извините, временные проблемы с ассистентом - попробуйте чуть позже."
                if self.channel in ("ws", "ws_test") and self.manager:
                    await self.manager.send_agent_message(
                        agent_id = str(self.agent_id),
                        payload = {
                            "type": "ai_response",
                            "message": {"text_response": fallback_text, "attachments": []},
                            "created_at": datetime.now(timezone.utc).isoformat(),
                            "thread_id": str(thread_id) if thread_id else None,
                            "project_id": str(project_id) if project_id else None
                        }
                    )
            except Exception:
                logging.exception("Failed to send fallback message on exception for %s", customer_id)
            return {"agent_id": customer_id, "agent_name": agent_name, "ok": False, "error": str(e)}


        # успешно получили assistant_response — нормализуем в текст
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
                return "\n".join(out)
            return str(resp)

        text = response_to_text(assistant_response) or ""
        if not text:
            return {"agent_id": customer_id, "agent_name": agent_name, "ok": False, "error": "empty_response"}

        reaction, _ = detect_feedback(text)
        _, feedback = detect_feedback(content)

        # assistant_messages = await assistant_response_handler.process_and_split_block_response(assistant_response, max_length=999)

        # Обработка ответа AI-агента
        assistant_messages = []
        try:
            if project_id:
                logging.info("Dispatch: bypassing assistant_response_handler for project_id=%s", project_id)
                if isinstance(assistant_response, list):
                    for item in assistant_response:
                        if isinstance(item, dict):
                            assistant_messages.append({
                                "text_response": str(item.get("text_response") or item.get("content") or ""),
                                "image_response": str(item.get("image_response") or item.get("image") or "")
                            })
                        else:
                            assistant_messages.append({"text_response": str(item), "image_response": ""})
                elif isinstance(assistant_response, dict):
                    assistant_messages.append({
                        "text_response": str(assistant_response.get("text_response") or assistant_response.get("content") or ""),
                        "image_response": str(assistant_response.get("image_response") or assistant_response.get("image") or "")
                    })
                else:
                    assistant_messages.append({"text_response": str(assistant_response), "image_response": ""})
            else:
                # assistant_messages = await assistant_response_handler.process_and_split_block_response(assistant_response, max_length=999)

                # нормализуем assistant_response в строку перед передачей в handler
                def _coerce_assistant_response_to_text(resp):
                    try:
                        if hasattr(resp, "final_output"):
                            val = resp.final_output
                        elif isinstance(resp, dict):
                            for k in ("final_output", "content", "answer", "text_response"):
                                if k in resp and isinstance(resp[k], (str, int, float)):
                                    return str(resp[k])
                            return json.dumps(resp, ensure_ascii=False)
                        elif isinstance(resp, (list, tuple)):
                            out = []
                            for it in resp:
                                if isinstance(it, (str, int, float)):
                                    out.append(str(it))
                                elif isinstance(it, dict):
                                    for k in ("final_output","content","text_response"):
                                        if k in it and isinstance(it[k], (str, int, float)):
                                            out.append(str(it[k])); break
                                    else:
                                        out.append(json.dumps(it, ensure_ascii=False))
                                else:
                                    out.append(str(it))
                            return "\n".join(out)
                        elif isinstance(resp, (str, bytes)):
                            return resp if isinstance(resp, str) else resp.decode('utf-8', errors='ignore')
                        else:
                            return str(resp)
                    except Exception:
                        return str(resp)

                text_payload = _coerce_assistant_response_to_text(assistant_response)

                assistant_messages = await assistant_response_handler.process_and_split_block_response(text_payload, max_length=999)
        except Exception:
            logging.exception("Failed to build assistant_messages; falling back to raw assistant_response")
            assistant_messages = [{"text_response": str(assistant_response), "image_response": ""}]

        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        # Отправка с попытками
        for assistant_message in assistant_messages:
            RETRIES = 0
            MAX_RETRIES = 3
            while RETRIES < MAX_RETRIES:
                try:
                    response_text = assistant_message["text_response"]
                    is_test = getattr(self, "test_mode", False)

                    # Подготовка attachments / images
                    assistant_images = []
                    img = assistant_message.get("image_response")
                    if img:
                        assistant_images = [img] if isinstance(img, str) else list(img)

                    # Отправка в WebSocket
                    if self.channel in ("ws", "ws_test"):
                        try:
                            await self.manager.send_agent_message(
                                agent_id = str(self.agent_id),
                                payload = {
                                    "type": "ai_response",
                                    "project_id": str(project_id) if project_id else None,
                                    "thread_id": str(thread_id) if thread_id else None,
                                    "message": {
                                        "text_response": response_text or "",
                                        "attachments": assistant_images or [],
                                    },
                                    "created_at": datetime.now(timezone.utc).isoformat()
                                }
                            )
                        except Exception:
                            logging.exception("Dispatch: manager.send_agent_message failed for %s", customer_id)
                            raise

                        if not is_test:
                            logging.info(f"Dispatch: message sent to {customer_id} via WS channel")
                            # try:
                            #     await bot_db.insert_bot_user_messages(
                            #         business_id = self.business_id,
                            #         business_name = self.business_name,
                            #         agent_id = self.agent_id,
                            #         service = "ws",
                            #         thread_id = thread_id,
                            #         customer_id = str(customer_id),
                            #         assistant_response = {"role": "assistant", "content": response_text},
                            #         business_response = None,
                            #         project_id = project_id
                            #     )
                            # except Exception:
                            #     logging.exception("bot_db.insert_bot_user_messages failed; continuing (won't retry sending to client)")
                        else:
                            try:
                                if hasattr(self.manager, "append_to_buffer"):
                                    self.manager.append_to_buffer(self.agent_id, role="assistant", message={"text_response": response_text, "attachments": assistant_images})
                            except Exception:
                                logging.exception("Не удалось добавить assistant_message в тестовый буфер")
                        break
                except Exception:
                    RETRIES += 1
                    logging.exception(f"Ошибка отправки сообщения агентом {self.agent_id} клиенту {customer_id}, попытка {RETRIES}/{MAX_RETRIES}")
                    await asyncio.sleep(1)
            if RETRIES >= MAX_RETRIES:
                logging.error(f"Dispatch: max retries reached for sending message to {customer_id}")
                return {"agent_id": customer_id, "agent_name": agent_name, "ok": False, "error": "failed_to_send"}
            
        return {"agent_id": customer_id, "agent_name": agent_name, "ok": True, "reaction": reaction, "response_text": text[:1000]}