# src/modules/clients/community_agents/dispatch_community.py

import json
import time
import logging
import asyncio
from uuid import UUID
from typing import Any, List
from collections import OrderedDict
from datetime import datetime, timezone
import uuid

from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.web.controllers.metrics import AI_INVOKE_TIMEOUTS
from src.modules.bots.handler.handler_agent_response import assistant_response_handler
from src.modules.clients.community_agents.agent_store_sqlite import list_agent_configs_sync
try:
    from src.modules.qdrant.client import get_qdrant_client_from_request
    qdrant_client = get_qdrant_client_from_request()
except Exception:
    qdrant_client = None

try:
    from src.modules.qdrant.client import get_openai_wrapper_from_request
    openai_wrapper = get_openai_wrapper_from_request()
except Exception:
    openai_wrapper = None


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

    async def cleanup_agents(self):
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
                        loop = asyncio.get_running_loop()
                        stop_coro = None
                        for name in ("stop","shutdown","close"):
                            if hasattr(agent, name):
                                maybe = getattr(agent, name)
                                if asyncio.iscoroutinefunction(maybe):
                                    stop_coro = maybe()
                                    break
                                else:
                                    try:
                                        maybe()
                                    except Exception:
                                        logging.exception("Error while closing agent sync")
                                    stop_coro = None
                                    break
                        if stop_coro:
                            loop.create_task(stop_coro)
                    except Exception:
                        logging.exception("Failed to schedule agent cleanup")
                self._agents.pop(cid, None)
                self._last_used.pop(cid, None)
                logging.info(f"Удалён агент для {cid} из-за неактивности")


    async def _prewarm_agents(self, customer_ids: list, init_concurrency: int = 20, init_timeout: float = 30.0):
        """Прогрев: создаём/инициализируем агентов для customer_id параллельно, но с ограничением init_concurrency.
        Minimize spike при массовой инициализации компонентов (OpenAI clients, qdrant и т.п.).
        """
        sem = asyncio.Semaphore(init_concurrency)
        async def _init_one(cid):
            async with sem:
                try:
                    agent = await self._get_agent(customer_id=cid, project_id=None)
                    if hasattr(agent, "ensure_initialized"):
                        try:
                            await asyncio.wait_for(agent.ensure_initialized(), timeout=init_timeout)
                        except asyncio.TimeoutError:
                            logging.warning("prewarm: ensure_initialized timed out for %s", cid)
                        except Exception:
                            logging.exception("prewarm: ensure_initialized failed for %s", cid)
                except Exception:
                    logging.exception("prewarm: failed creating/initializing agent for %s", cid)

        tasks = [asyncio.create_task(_init_one(cid)) for cid in set(customer_ids)]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


    async def bulk_dispatch_messages(self,
        requests: list,
        concurrency: int = 200,
        prewarm: bool = True,
        init_concurrency: int = 20,
        per_request_timeout: int = 60
    ) -> dict:
        """requests: list of dicts with keys:
            - thread_id, customer_id, content, images (opt), files (opt), project_id (opt)
        Возвращает summary: {'total':n, 'ok':x, 'errors': y, 'results': [...]}
        """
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
                    # timeout для каждого invoke: если медленно - отметим как ошибку
                    coro = self.dispatch_user_message(
                        thread_id=thread_id,
                        customer_id=customer_id,
                        content=content,
                        images=images,
                        files=files,
                        project_id=project_id
                    )
                    await asyncio.wait_for(coro, timeout=per_request_timeout)
                    logging.info("bulk_dispatch: success for customer=%s", customer_id)
                    return {"customer_id": customer_id, "ok": True, "error": None}
                except asyncio.TimeoutError:
                    logging.error("bulk_dispatch: timeout for customer=%s", customer_id)
                    return {"customer_id": customer_id, "ok": False, "error": "timeout"}
                except Exception as e:
                    logging.exception("bulk_dispatch: error for customer=%s", customer_id)
                    return {"customer_id": customer_id, "ok": False, "error": str(e)}

        # Создаём таски (но семафор ограничит одновременное выполнение)
        tasks = [asyncio.create_task(_worker(req)) for req in requests]

        # Ждём выполнения всех (return_exceptions=True чтобы не ломало)
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Собираем summary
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
        concurrency: int = 200,
        prewarm: bool = True,
        init_concurrency: int = 20,
        per_request_timeout: int = 60
    ) -> dict:
        """Запускает обработку `content` параллельно на всех агентах,
        которые сохранены в agent_configs.

        Возвращает summary аналогично bulk_dispatch_messages.
        """
        # Загружаем все конфиги агентов (без фильтра по business_id)
        all_agents = list_agent_configs_sync()

        if not all_agents:
            return {"total": 0, "ok": 0, "errors": 0, "results": []}

        # Построим requests: customer_id = agent_id из config
        requests = []
        for i, cfg in enumerate(all_agents):
            aid = str(cfg.get("agent_id") or cfg.get("agent", {}).get("agent_id") or f"agent-{i}")
            name = cfg.get("agent_name") or (cfg.get("agent") or {}).get("agent_name") or aid

            # Простая детекция "нравится"/"не нравится"
            txt = (content or "").lower()
            feedback = None
            if ("нрав" in txt) or ("лайк" in txt) or ("like" in txt):
                feedback = "like"
            if ("не нрав" in txt) or ("не нравится" in txt) or ("dislike" in txt):
                feedback = "dislike"

            requests.append({
                "thread_id": str(thread_id) if thread_id else str(uuid.uuid4()),
                "customer_id": aid,
                "content": content,
                "images": images,
                "files": files,
                "project_id": project_id,
                "meta": {"agent_name": name, "from_broadcast": True, "feedback": feedback}
            })

        # Используем существующий bulk_dispatch_messages (prewarm + concurrency)
        summary = await self.bulk_dispatch_messages(
            requests = requests,
            concurrency = concurrency,
            prewarm = prewarm,
            init_concurrency = init_concurrency,
            per_request_timeout = per_request_timeout
        )
        return summary


    async def _get_agent(self, 
        customer_id: str | None = None, 
        project_id: str | None = None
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
                    # Попробуем корректно остановить эвиктнутый агент в фоне
                    loop = asyncio.get_running_loop()

                    # Если agent.stop возвращает coroutine - запустим её
                    stop_coro = None
                    for name in ("stop", "shutdown", "close"):
                        if hasattr(evicted_agent, name):
                            maybe = getattr(evicted_agent, name)
                            if asyncio.iscoroutinefunction(maybe):
                                stop_coro = maybe()
                                break
                            else:
                                try:
                                    maybe()
                                except Exception:
                                    logging.exception("Error while closing evicted agent sync")
                                stop_coro = None
                                break
                    if stop_coro:
                        loop.create_task(stop_coro)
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
                business_id = str(self.business_id)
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
        project_id: str | UUID = None
    ):
        """Отправляет ответ AI-агента пользователю
        session_id определяет, какой экземпляр агента использовать.
        """
        # Создаем или получаем агента из кэша
        ai = await self._get_agent(customer_id, project_id)
        logging.info(f"Всего агентов в кеше: {len(self._agents)}")

        ptools = []
        knowledge_options = None

        # BEGIN: build knowledge options per project/meta
        try:
            project_meta = {}
            # if project_id:
            #     rows_meta = await db_conn.execute_query("""
            #         SELECT meta 
            #         FROM bots.projects 
            #         WHERE business_id = $1 AND project_id = $2 
            #         LIMIT 1
            #     """, params=(str(self.business_id), str(project_id)), fetch=True)
            #     if rows_meta:
            #         project_meta = rows_meta[0].get("meta") or {}
            #         if isinstance(project_meta, str):
            #             try:
            #                 project_meta = json.loads(project_meta)
            #             except Exception:
            #                 project_meta = {}

            # policy: mode {"pinned", "selected", "all"}
            kmode = (project_meta or {}).get("knowledge_mode", "pinned")
            kselected = (project_meta or {}).get("knowledge_active") or []
            if isinstance(kselected, str):
                try:
                    kselected = json.loads(kselected)
                except Exception:
                    kselected = [kselected]

            # Инструменты проекта
            ptools = project_meta.get("tools") or []
            if isinstance(ptools, str):
                try:
                    ptools = json.loads(ptools)
                except Exception:
                    ptools = [ptools] if ptools else []

            knowledge_options = {
                "mode": kmode,
                "selected_ids": list(kselected) if isinstance(kselected, (list,tuple)) else [],
                "top_k": 5
            }
        except Exception:
            logging.exception("Failed to build knowledge_options; continuing without it")
            knowledge_options = None

        try:
            # Вызываем нужный метод агента
            assistant_response = await asyncio.wait_for(
                ai.invoke_for_user_agent(
                    user_message = content,
                    business_id = self.business_id,
                    business_name = self.business_name,
                    agent_id = self.agent_id,
                    thread_id = thread_id,
                    customer_id = customer_id,
                    project_id = project_id,
                    attachments = images, 
                    files_meta = files,
                    knowledge_options = knowledge_options,
                    all_project_tools = ptools,
                ), timeout=60
            )
            if isinstance(assistant_response, dict) and "final_output" in assistant_response:
                assistant_raw = assistant_response.get("final_output")
                assistant_response = assistant_raw
        except asyncio.TimeoutError:
            logging.error("AI invoke timed out for agent=%s customer=%s", self.agent_id, customer_id)
            try:
                AI_INVOKE_TIMEOUTS.inc()
            except Exception:
                logging.exception("Failed to inc AI_INVOKE_TIMEOUTS")

            if not self.manager:
                logging.info("WS нету)))")
                return
            
            try:
                # Если вышла ошибка - отправим пользователю дружелюбный fallback
                fallback_text = "Извините, временные проблемы с ассистентом - попробуйте чуть позже."
                if self.channel == "ws" and self.manager:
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
                logging.exception("Failed to send fallback message after timeout")
            raise
        except Exception as e:
            logging.exception("Error invoking agent for customer %s: %s", customer_id, e)
            raise

        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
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
                assistant_messages = await assistant_response_handler.process_and_split_block_response(assistant_response, max_length=999)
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
                raise RuntimeError("Failed to send message after retries")