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

from src.modules.clients.community_agents.posts_repo import get_post_id_by_task, toggle_reaction
from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.community_agents.utils import detect_feedback
from src.modules.clients.web.controllers.metrics import AI_INVOKE_TIMEOUTS
from src.modules.bots.handler.handler_agent_response import assistant_response_handler
from src.modules.clients.community_agents.agent_store_db import get_agent_config, list_agent_configs
from src.modules.clients.community_agents.instructions import _normalize_persona_cfg, build_instruction, combine_instructions

async def build_system_instruction_for_customer(agent_id: str, override_type: str | None = None) -> tuple[str | None, dict | None]:
    """Возвращает (system_instruction, cfg).
    Использует поле cfg['instruction_type'] или cfg['persona'].get('default_type') для выбора типа.
    """
    logging.info(f"[build_system_instruction_for_customer] override_type: {override_type}")

    try:
        cfg = await get_agent_config(str(agent_id))
    except Exception:
        logging.exception("Failed to load agent config for %s", agent_id)
        cfg = None

    # Нормализуем profile из cfg (поддерживает cfg.profile, cfg.persona, плоскую структуру)
    persona_meta = _normalize_persona_cfg(cfg if isinstance(cfg, dict) else {})
    
    try:
        system_instr = build_instruction(persona_meta, content_type=override_type)
    except Exception:
        logging.exception("Failed to build instruction for %s with type=%s", agent_id, override_type)
        system_instr = combine_instructions("")
    return system_instr, cfg

import json as _json  # вверху файла, если ещё не импортирован

def extract_gender_simple(cfg) -> str | None:
    """Жёстко: ожидаем структуру как в примере.
    Возвращает "female" или "male" или None.
    """
    try:
        if not cfg:
            return None
        cfg_obj = cfg

        # если cfg — json-строка
        # if isinstance(cfg, str):
        #     try:
        #         cfg_obj = _json.loads(cfg)
        #     except Exception:
        #         return None
        # elif isinstance(cfg, dict):
        #     cfg_obj = cfg
        # else:
        #     return None

        profile = cfg_obj.get("profile")
        if not profile or not isinstance(profile, dict):
            return None

        g = profile.get("gender")
        if not g:
            return None

        s = str(g).strip().lower()
        if s in ("female", "f", "woman", "girl", "женский", "жен"):
            return "female"
        if s in ("male", "m", "man", "boy", "мужской", "муж"):
            return "male"
        
        # попытка contains
        if "female" in s or "жен" in s:
            return "female"
        if "male" in s or "муж" in s:
            return "male"
    except Exception:
        return None

    return None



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
                async with self._agents_lock:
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
                
                async with self._agents_lock:
                    self._agents.pop(cid, None)
                    self._last_used.pop(cid, None)

                logging.info(f"Удалён агент для {cid} из-за неактивности")


    async def _prewarm_agents(self, 
        agent_ids: list, 
        init_concurrency: int = 10, 
        init_timeout: float = 30.0,
        default_instruction_type: str | None = None
    ):
        """Прогрев: создаём/инициализируем агентов для customer_id параллельно, но с ограничением init_concurrency.
        Minimize spike при массовой инициализации компонентов (OpenAI clients, qdrant и т.п.).
        """
        sem = asyncio.Semaphore(init_concurrency)
        async def _init_one(aid):
            async with sem:
                try:
                    system_instr, cfg = await build_system_instruction_for_customer(agent_id = aid, override_type = default_instruction_type)
                    agent = await self._get_agent(agent_id = aid, project_id = None)
                    try:
                        await asyncio.wait_for(agent.ensure_initialized(all_project_tools=None, system_instruction=system_instr), timeout=init_timeout)
                    except Exception:
                        logging.exception("prewarm: ensure_initialized failed for %s", aid)
                except Exception:
                    logging.exception("prewarm: failed creating/initializing agent for %s", aid)

        tasks = [asyncio.create_task(_init_one(aid)) for aid in set(filter(None, agent_ids))]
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
            agent_ids = [r.get("agent_id") for r in requests if r.get("agent_id")]
            try:
                await self._prewarm_agents(agent_ids, init_concurrency=init_concurrency)
            except Exception:
                logging.exception("bulk_dispatch: prewarm failed; continuing")

        sem = asyncio.Semaphore(concurrency)

        async def _worker(req):
            async with sem:
                thread_id = req.get("thread_id")
                agent_id = req.get("agent_id")
                content = req.get("content", "")
                images = req.get("images", None)
                files = req.get("files", None)
                project_id = req.get("project_id", None)

                try:
                    meta = req.get("meta") or {}
                    coro = self.dispatch_user_message(
                        thread_id = thread_id,
                        agent_id = agent_id,
                        content = content,
                        images = images,
                        files = files,
                        project_id = project_id,
                        meta = meta
                    )
                    res = await asyncio.wait_for(coro, timeout=per_request_timeout)
                    logging.info("bulk_dispatch: success for customer=%s", agent_id)
                    return res
                except asyncio.TimeoutError:
                    logging.error("bulk_dispatch: timeout for customer=%s", agent_id)
                    return {"agent_id": agent_id, "ok": False, "error": "timeout"}
                except Exception as e:
                    logging.exception("bulk_dispatch: error for customer=%s", agent_id)
                    return {"agent_id": agent_id, "ok": False, "error": str(e)}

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
        instruction_type: str | None = None,
        broadcast_task_id: str | None = None,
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

        try:
            if getattr(self, "manager", None):
                dispatch_key = str(self.business_id or "global-broadcast")
                await self.manager.send_agent_message(dispatch_key, {
                    "type": "broadcast_started",
                    "task_thread": str(thread_id),
                    "task_id": broadcast_task_id,
                    "total_agents": len(all_agents),
                    "started_at": datetime.now(timezone.utc).isoformat()
                })
        except Exception:
            logging.exception("notify broadcast_started failed")

        # Построим requests: customer_id = agent_id из config
        requests = []
        for i, cfg in enumerate(all_agents):
            aid = str(cfg.get("agent_id") or cfg.get("agent", {}).get("agent_id") or f"agent-{i}")
            name = cfg.get("agent_name") or (cfg.get("agent") or {}).get("agent_name") or aid
            _, feedback = detect_feedback(content)

            requests.append({
                "thread_id": str(thread_id) if thread_id else str(uuid.uuid4()),
                "agent_id": aid,
                "content": content,
                "images": images,
                "files": files,
                "project_id": project_id,
                "meta": {
                    "agent_name": name, 
                    "from_broadcast": True, 
                    "feedback": feedback, 
                    "instruction_type": instruction_type,
                    "broadcast_task_id": broadcast_task_id,
                }
            })

        # Prewarm agents
        if prewarm:
            agent_ids = [r.get("agent_id") for r in requests if r.get("agent_id")]
            try:
                await self._prewarm_agents(agent_ids, init_concurrency=init_concurrency, init_timeout=30.0, default_instruction_type=instruction_type)
            except Exception:
                logging.exception("bulk_dispatch: prewarm failed; continuing")

        summary = await self.bulk_dispatch_messages(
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

        try:
            if getattr(self, "manager", None):
                dispatch_key = str(self.business_id or "global-broadcast")
                await self.manager.send_agent_message(dispatch_key, {
                    "type": "broadcast_done",
                    "task_id": broadcast_task_id, 
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                    "summary": summary
                })
        except Exception:
            logging.exception("notify broadcast_done failed")

        return {"summary": {**counts}, "details": details}


    async def _get_agent(self, 
        agent_id: str | None = None, 
        project_id: str | None = None,
    ):
        """Возвращает существующего агента из кэша 
        или создаёт новый для agent_id.
        """
        # Формируем ключ
        key_customer = str(agent_id)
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
                agent_id = agent_id if agent_id is not None else self.agent_id,
                access_token = self.access_token,
                customer_id = agent_id,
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
        agent_id: str, 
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
        ai = await self._get_agent(agent_id, project_id)
        logging.info(f"Всего агентов в кеше: {len(self._agents)}")

        # Нормализуем meta ДО построения system_instruction, чтобы можно было прокинуть override_type
        meta = meta or {}
        override_type = meta.get("instruction_type") or None

        # Сформируем system_instruction из конфига агента
        try:
            system_instr, cfg = (None, None)
            if agent_id:
                system_instr, cfg = await build_system_instruction_for_customer(agent_id = agent_id, override_type = override_type)

            agent_name = (cfg.get("agent_name") if isinstance(cfg, dict) else None) or str(agent_id)
            agent_gender = extract_gender_simple(cfg)
            if agent_gender == "female":
                agent_avatar = "/store/images/defult_famale_avatar.svg"
            elif agent_gender == "male":
                agent_avatar = "/store/images/defult_male_avatar.svg"
            else:
                agent_avatar = "/store/images/defult_avatar.svg"
        except Exception:
            logging.exception("Failed to build system_instruction; falling back to empty")
            system_instr = None
            agent_name = str(agent_id)

        try:
            coro = ai.invoke_for_user_agent(
                user_message = content,
                business_id = self.business_id,
                business_name = self.business_name,
                agent_id = self.agent_id,
                thread_id = thread_id,
                customer_id = agent_id,
                project_id = project_id,
                attachments = images,
                files_meta = files,
                system_instruction = system_instr,
            )

            if invoke_timeout is not None:
                assistant_response = await asyncio.wait_for(coro, timeout=invoke_timeout)
            else:
                assistant_response = await coro

        except asyncio.TimeoutError:
            try:
                AI_INVOKE_TIMEOUTS.inc()
            except Exception:
                logging.exception("Failed to inc AI_INVOKE_TIMEOUTS")
            return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": "timeout"}
        except Exception as e:
            logging.exception("Error invoking agent for customer %s: %s", agent_id, e)
            return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": str(e)}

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
            return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": "empty_response"}

        reaction, _ = detect_feedback(text)
        _, feedback = detect_feedback(content)

        # Обработка ответа AI-агента
        assistant_messages = []
        try:
            # task_id может пригодиться в логах / дальнейшей обработке
            task_id_for_payload = (meta or {}).get("broadcast_task_id")

            # Сначала пробуем взять final_output (поскольку у тебя ответ 100% там)
            text_payload = None
            try:
                if hasattr(assistant_response, "final_output"):
                    text_payload = getattr(assistant_response, "final_output")
                elif isinstance(assistant_response, dict) and "final_output" in assistant_response:
                    text_payload = assistant_response.get("final_output")
            except Exception:
                text_payload = None

            # fallback: универсальная нормализация в строку (response_to_text уже определена выше)
            if not text_payload:
                try:
                    text_payload = response_to_text(assistant_response)
                except Exception:
                    text_payload = str(assistant_response)

            text_payload = (text_payload or "").strip()

            # Поддерживаем возможную картинку/attachments, ищем поля image/image_response
            image_payload = ""
            try:
                if isinstance(assistant_response, dict):
                    image_payload = assistant_response.get("image_response") or assistant_response.get("image") or ""
                elif hasattr(assistant_response, "image_response"):
                    image_payload = getattr(assistant_response, "image_response")
            except Exception:
                image_payload = ""

            assistant_messages = [{
                "text_response": str(text_payload or ""),
                "image_response": image_payload or ""
            }]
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

                    # Подготовка attachments / images
                    assistant_images = []
                    img = assistant_message.get("image_response")
                    if img:
                        assistant_images = [img] if isinstance(img, str) else list(img)

                    # Читаем task_id - то есть пост
                    task_id_for_payload = None
                    try:
                        task_id_for_payload = (meta or {}).get("broadcast_task_id")
                    except Exception:
                        task_id_for_payload = None

                    # Отправка в WebSocket
                    if self.channel in ("ws", "ws_test"):
                        try:
                            dispatch_key = str(self.business_id or "global-broadcast")
                            await self.manager.send_agent_message(
                                agent_id = dispatch_key,
                                payload = {
                                    "type": "ai_response",
                                    "task_id": task_id_for_payload, 
                                    "agent_id": agent_id,
                                    "agent_name": agent_name,
                                    "agent_gender": agent_gender, 
                                    "agent_avatar": agent_avatar, 
                                    "project_id": str(project_id) if project_id else None,
                                    "thread_id": str(thread_id) if thread_id else None,
                                    "message": {
                                        "text_response": response_text or "",
                                        "attachments": assistant_images or [],
                                        "reaction": reaction
                                    },
                                    "created_at": datetime.now(timezone.utc).isoformat()
                                }
                            )
                        except Exception:
                            logging.exception("Dispatch: manager.send_agent_message failed for %s", agent_id)
                            raise

                        # после успешной отправки ws-уведомления
                        try:
                            if task_id_for_payload:
                                try:
                                    # Помощники для обработки ответа агента
                                    def _normalize_reaction(r):
                                        if r is None:
                                            return None
                                        if isinstance(r, int):
                                            if r in (1, -1): return r
                                            return 0
                                        r = str(r).strip().lower()
                                        if r in ("1","+1","like","positive","positive_reaction","agree"):
                                            return 1
                                        if r in ("-1","dislike","negative","no","reject"):
                                            return -1
                                        # neutral / other
                                        return 0

                                    parsed_reaction = None
                                    parsed_comment = None

                                    # response_text может быть JSON-строкой {"reaction":"neutral","comment":"..."}
                                    try:
                                        obj = json.loads(response_text) if response_text else None
                                        if isinstance(obj, dict):
                                            if "reaction" in obj:
                                                parsed_reaction = obj.get("reaction")
                                            if "comment" in obj:
                                                parsed_comment = obj.get("comment")
                                            # иногда payload может иметь text/answer keys
                                            if parsed_comment is None:
                                                for k in ("text","text_response","content","answer"):
                                                    if k in obj and isinstance(obj[k], str):
                                                        parsed_comment = obj[k]
                                                        break
                                    except Exception:
                                        obj = None

                                    # fallback: если не JSON — примитивно разделим по первой новой строке или по шаблону "reaction: ...\ncomment: ..."
                                    if parsed_reaction is None and parsed_comment is None and response_text:
                                        # попытка найти шаблон "reaction: <word>" и остальное — comment
                                        import re
                                        m = re.search(r"reaction\s*[:=-]\s*(\w+)", response_text, flags=re.IGNORECASE)
                                        if m:
                                            parsed_reaction = m.group(1)
                                            # удалим найденную часть из текста и возьмём остаток как comment
                                            parsed_comment = re.sub(r"reaction\s*[:=-]\s*\w+", "", response_text, flags=re.IGNORECASE).strip()
                                        else:
                                            # если ничего не найдено — весь текст рассматриваем как comment
                                            parsed_comment = response_text

                                    # Конвертируем реакцию в числовой вид (1 / -1 / 0)
                                    reaction_value = None
                                    if parsed_reaction is not None:
                                        # нормализация: может быть словом или числом
                                        try:
                                            # если parsed_reaction уже число в строке
                                            reaction_value = _normalize_reaction(parsed_reaction)
                                        except Exception:
                                            reaction_value = _normalize_reaction(str(parsed_reaction))

                                    # Сначала — если есть reaction и task_id — применить его к post (через get_post_id_by_task + toggle_reaction)
                                    if parsed_reaction is not None and task_id_for_payload:
                                        try:
                                            # получаем post_id по task_id
                                            post_id = await get_post_id_by_task(task_id_for_payload)
                                            if post_id:
                                                # используем agent_id как author/user для реакции (можно сменить)
                                                user_for_reaction = agent_id
                                                # если reaction_value == 0 (neutral) — можно опционально очищать реакцию; здесь пропустим заменой на 0 -> не изменяем
                                                if reaction_value in (1, -1):
                                                    try:
                                                        # toggle_reaction возвращает {like_count, dislike_count}
                                                        res = await toggle_reaction(post_id, user_for_reaction, reaction_value)
                                                        # сообщаем клиентам об обновлённых счётчиках
                                                        try:
                                                            await self.manager.send_agent_message(
                                                                agent_id = dispatch_key,
                                                                payload = {
                                                                    "type": "reaction_updated",
                                                                    "post_id": post_id,
                                                                    "user_id": user_for_reaction,
                                                                    "reaction": reaction_value,
                                                                    "like_count": res.get("like_count"),
                                                                    "dislike_count": res.get("dislike_count")
                                                                }
                                                            )
                                                        except Exception:
                                                            logging.exception("Failed to notify reaction_updated for post %s", post_id)
                                                    except Exception:
                                                        logging.exception("Failed to apply reaction for post %s by user %s", post_id, user_for_reaction)
                                        except Exception:
                                            logging.exception("Failed to map task_id -> post_id for reaction handling: %s", task_id_for_payload)

                                    # Затем — если есть comment (или просто текст), сохраняем его как комментарий
                                    if parsed_comment:
                                        try:
                                            # create_comment_for_task должен возвращать dict с post_id и created/author и т.д.
                                            from src.modules.clients.community_agents.posts_repo import create_comment_for_task
                                            comment = await create_comment_for_task(
                                                task_id_for_payload,
                                                author_id = agent_id,
                                                author_name = agent_name,
                                                author_gender = agent_gender, 
                                                author_avatar = agent_avatar, 
                                                text = parsed_comment,
                                            )
                                            if comment and isinstance(comment, dict):
                                                comment["author_gender"] = agent_gender
                                                comment["author_avatar"] = agent_avatar

                                            # уведомляем UI о новом комментарии
                                            dispatch_key = str(self.business_id or "global-broadcast")
                                            try:
                                                await self.manager.send_agent_message(
                                                    agent_id = dispatch_key,
                                                    payload = {
                                                        "type": "comment_added",
                                                        "post_id": comment["post_id"],
                                                        "comment": comment,
                                                        "created_at": comment.get("created")
                                                    }
                                                )
                                            except Exception:
                                                logging.exception("Failed to notify comment_added for post %s", comment.get("post_id"))
                                        except Exception:
                                            logging.exception("Failed to persist AI comment for task %s", task_id_for_payload)
                                except Exception:
                                    logging.exception("Failed to persist AI reaction/comment for task %s", task_id_for_payload)
                        except Exception:
                            logging.exception("post-comment notify failed")
                        break
                except Exception:
                    RETRIES += 1
                    logging.exception(f"Ошибка отправки сообщения агентом {self.agent_id} клиенту {agent_id}, попытка {RETRIES}/{MAX_RETRIES}")
                    await asyncio.sleep(1)
            if RETRIES >= MAX_RETRIES:
                logging.error(f"Dispatch: max retries reached for sending message to {agent_id}")
                return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": "failed_to_send"}
            
        return {"agent_id": agent_id, "agent_name": agent_name, "ok": True, "reaction": reaction, "response_text": text[:1000]}