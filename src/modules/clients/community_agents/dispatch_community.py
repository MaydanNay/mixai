# src/modules/clients/community_agents/dispatch_community.py

import re
import json
import time
import uuid
import logging
import asyncio
from uuid import UUID
from typing import Any, List
from collections import OrderedDict
from datetime import datetime, timezone

from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.web.controllers.metrics import AI_INVOKE_TIMEOUTS
from src.modules.clients.community_agents.agent_store_db import list_agent_configs
from src.modules.bots.handler.handler_agent_response import assistant_response_handler
from src.modules.clients.community_agents.posts_repo import get_post_id_by_task, toggle_reaction
from src.modules.clients.community_agents.utils import build_system_instruction_for_customer, extract_gender_simple, parse_reaction_to_int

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
        """Прогрев: создаём / инициализируем агентов для agent_id параллельно, но с ограничением init_concurrency.
        Minimize spike при массовой инициализации компонентов (OpenAI clients, qdrant и т.п.).
        """
        sem = asyncio.Semaphore(init_concurrency)
        async def _init_one(aid):
            async with sem:
                try:
                    system_instr, cfg = await build_system_instruction_for_customer(
                        agent_id = aid, 
                        override_type = default_instruction_type
                    )
                    agent = await self._get_agent(
                        agent_id = aid, 
                        project_id = None
                    )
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
        platform: str | None = None,
        strict_platform: bool = False,  
    ) -> dict:
        """Запускает обработку `content` параллельно на всех агентах,
        которые сохранены в agent_configs.
        """
        # Загружаем все конфиги агентов
        try:
            all_agents = await list_agent_configs()
        except Exception:
            logging.exception("broadcast_user_message: failed to load agent configs")
            all_agents = []

        # logging.info(f"[broadcast_user_message] all_agents:\n{all_agents}")

        requested_platform = None
        if platform:
            requested_platform = str(platform).strip().lower()
            matched = []
            for cfg in all_agents:
                cand = (
                    cfg.get("platforms") or
                    cfg.get("preferred_channels") or
                    cfg.get("channels") or
                    (cfg.get("profile") or {}).get("preferred_channels") or
                    []
                )
                items = []
                if isinstance(cand, str):
                    items = [s.strip().lower() for s in cand.split(',') if s.strip()]
                elif isinstance(cand, (list, tuple, set)):
                    items = [str(x).strip().lower() for x in cand if x is not None and str(x).strip()]
                if requested_platform in items:
                    matched.append(cfg)

            if matched:
                logging.info("broadcast_user_message: filtering agents by platform=%s -> %d matched", requested_platform, len(matched))
                all_agents = matched
            else:
                # fallback behavior
                if strict_platform:
                    logging.info("broadcast_user_message: no agents matched platform=%s and strict_platform=True — aborting", requested_platform)
                    return {"total": 0, "ok": 0, "errors": 0, "results": []}
                else:
                    logging.info("broadcast_user_message: no agents matched platform=%s — fallback to all agents", requested_platform)
        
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
            aid = str(cfg.get("agent_id") or f"agent-{i}")
            aname = cfg.get("agent_name") or aid
            req_meta = {
                "agent_name": aname,
                "from_broadcast": True,
                "feedback": "",
                "instruction_type": instruction_type,
                "broadcast_task_id": broadcast_task_id,
            }
            if requested_platform:
                req_meta["platform"] = requested_platform

            requests.append({
                "thread_id": str(thread_id) if thread_id else str(uuid.uuid4()),
                "agent_id": aid,
                "content": content,
                "images": images,
                "files": files,
                "project_id": project_id,
                "meta": req_meta
            })

        # Prewarm agents
        if prewarm:
            agent_ids = [r.get("agent_id") for r in requests if r.get("agent_id")]
            try:
                await self._prewarm_agents(
                    agent_ids = agent_ids, 
                    init_concurrency = init_concurrency, 
                    init_timeout = 30.0, 
                    default_instruction_type = instruction_type
                )
            except Exception:
                logging.exception("bulk_dispatch: prewarm failed; continuing")

        summary = await self.bulk_dispatch_messages(
            requests = requests,
            concurrency = concurrency,
            prewarm = prewarm,
            init_concurrency = init_concurrency,
            per_request_timeout = per_request_timeout
        )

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
        # logging.info(f"Всего агентов в кеше: {len(self._agents)}")

        # Нормализуем meta ДО построения system_instruction
        meta = meta or {}
        override_type = meta.get("instruction_type") or None

        try:
            # Сформируем system_instruction из конфига агента
            system_instr, cfg = (None, None)
            if agent_id:
                system_instr, cfg = await build_system_instruction_for_customer(agent_id = agent_id, override_type = override_type)

            # Другие данные агента
            agent_name = (cfg.get("agent_name") if isinstance(cfg, dict) else None) or str(agent_id)
            
            agent_gender = extract_gender_simple(cfg)
            if agent_gender == "female":
                agent_avatar = "/store/images/default_female_avatar.svg"
            elif agent_gender == "male":
                agent_avatar = "/store/images/default_male_avatar.svg"
            else:
                agent_avatar = "/store/images/default_avatar.svg"
        except Exception:
            logging.exception("Failed to build system_instruction; falling back to empty")
            system_instr = None
            agent_name = "Агент"
            agent_gender = "other"
            agent_avatar =  "/store/images/default_avatar.svg"

        try:
            coro = ai.invoke_for_user_agent(
                user_message = content,
                business_id = self.business_id,
                business_name = self.business_name,
                agent_id = agent_id,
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


        def response_to_text(resp):
            if not resp:
                return ""
            fo = resp.get("final_output") if isinstance(resp, dict) else getattr(resp, "final_output", None)
            return str(fo) if fo is not None else ""


        # единый источник текста — final_output
        text_payload = response_to_text(assistant_response).strip()
        if not text_payload:
            return {"agent_id": agent_id, "agent_name": agent_name, "ok": False, "error": "empty_response"}

        # Поддерживаем возможную картинку/attachments
        image_payload = ""
        try:
            if isinstance(assistant_response, dict):
                image_payload = assistant_response.get("image_response") or assistant_response.get("image") or ""
            elif hasattr(assistant_response, "image_response"):
                image_payload = getattr(assistant_response, "image_response")
        except Exception:
            image_payload = ""

        # assistant_messages = [{
        #     "text_response": str(text_payload or ""),
        #     "image_response": image_payload or ""
        # }]

        assistant_messages = await assistant_response_handler.process_and_split_block_response(
            assistant_response = assistant_response, 
            max_length = 999, 
            allow_block_split = False
        )
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        # Отправка с попытками
        for assistant_message in assistant_messages:
            RETRIES = 0
            MAX_RETRIES = 3
            while RETRIES < MAX_RETRIES:
                try:
                    response_text = assistant_message.get("text_response")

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
                        # dispatch_key = str(self.business_id or "global-broadcast")
                        dispatch_key = "global-broadcast" if True else str(self.business_id or "global-broadcast")

                        # try:
                        #     await self.manager.send_agent_message(
                        #         agent_id = dispatch_key,
                        #         payload = {
                        #             "type": "ai_response",
                        #             "task_id": task_id_for_payload, 
                        #             "agent_id": agent_id,
                        #             "agent_name": agent_name,
                        #             "agent_gender": agent_gender, 
                        #             "agent_avatar": agent_avatar, 
                        #             "project_id": str(project_id) if project_id else None,
                        #             "thread_id": str(thread_id) if thread_id else None,
                        #             "message": {
                        #                 "text_response": response_text or "",
                        #                 "attachments": assistant_images or [],
                        #             },
                        #             "created_at": datetime.now(timezone.utc).isoformat(),
                        #             "idempotency_key": f"ai_resp_{task_id_for_payload}_{agent_id}_{int(time.time())}"
                        #         }
                        #     )
                        # except Exception:
                        #     logging.exception("Dispatch: manager.send_agent_message failed for %s", agent_id)
                        #     raise

                        # после успешной отправки ws-уведомления
                        try:
                            if task_id_for_payload:
                                parsed_reaction = None
                                parsed_comment = None
                                maybe_obj = None
                                try:
                                    if isinstance(assistant_response, dict) and "final_output" in assistant_response:
                                        fo = assistant_response.get("final_output")
                                    else:
                                        fo = getattr(assistant_response, "final_output", None)

                                    if isinstance(fo, str):
                                        maybe_obj = json.loads(fo)
                                    elif isinstance(fo, dict):
                                        maybe_obj = fo
                                    else:
                                        maybe_obj = None
                                except Exception:
                                    maybe_obj = None

                                if isinstance(maybe_obj, dict):
                                    parsed_reaction = maybe_obj.get("reaction")
                                    parsed_comment = maybe_obj.get("comment")

                                # Конвертируем реакцию в числовой вид (1 / -1 / 0)
                                if parsed_reaction is not None:
                                    try:
                                        reaction_int = parse_reaction_to_int(parsed_reaction)
                                    except Exception:
                                        reaction_int = None
    
                                    # Если распознали только like или dislike — применяем
                                    if reaction_int in (1, -1):
                                        try:
                                            post_id = await get_post_id_by_task(task_id_for_payload)
                                            if post_id:
                                                res = await toggle_reaction(post_id, agent_id, reaction_int)
                                                        
                                                try:
                                                    # Сообщаем клиентам об обновлённых счётчиках
                                                    await self.manager.send_agent_message(
                                                        agent_id = dispatch_key,
                                                        payload = {
                                                            "type": "reaction_updated",
                                                            "post_id": post_id,
                                                            "task_id": task_id_for_payload,
                                                            "user_id": agent_id,
                                                            "reaction": reaction_int,
                                                            "like_count": res.get("like_count"),
                                                            "dislike_count": res.get("dislike_count"),
                                                            "updated_at": datetime.now(timezone.utc).isoformat()
                                                        }
                                                    )
                                                except Exception:
                                                    logging.exception("Failed to notify reaction_updated for post %s", post_id)
                                        except Exception:
                                            logging.exception("Failed to map task_id -> post_id for reaction handling: %s", task_id_for_payload)
                                    else:
                                        pass

                                    if parsed_comment:
                                        try:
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

                                            try:
                                                # Сообщаем клиентам о новом комментарии
                                                await self.manager.send_agent_message(
                                                    agent_id = dispatch_key,
                                                    payload = {
                                                        "type": "comment_added",
                                                        "post_id": comment["post_id"],
                                                        "task_id": task_id_for_payload,
                                                        "comment": comment,
                                                        "created_at": comment.get("created")
                                                    }
                                                )
                                            except Exception:
                                                logging.exception("Failed to notify comment_added for post %s", comment.get("post_id"))
                                        except Exception:
                                            logging.exception("Failed to persist AI comment for task %s", task_id_for_payload)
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

        return {
            "agent_id": agent_id,
            "agent_name": agent_name,
            "ok": True,
            "response_text": text_payload[:1000]
        }
