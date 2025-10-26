# src/modules/clients/community_agents/agent.py

import os
import re
import json
import time
import httpx
import base64
import logging
import asyncio
from uuid import UUID
from openai import AsyncOpenAI
from urllib.parse import urljoin
from types import SimpleNamespace
from datetime import datetime, timezone
from typing import Dict, List, Optional
from qdrant_client import AsyncQdrantClient
from agents import Agent, ModelSettings, Runner

from src.server.mcp.mcp_rag import RAGServer
from src.server.mcp.mcp_memory import MemoryServer
from src.modules.base.utils.openai_client import OpenAIWrapper
from src.modules.bots.assistant.subagents import OpenAIAgents
from src.database.db_queries_history import _normalize_to_role_content
from src.modules.clients.community_agents.agent_store_db import get_agent_config

PUBLIC_BASE = os.environ.get("MXR_PUBLIC_BASE_URL", "https://mxr.kz").rstrip("/")
LOCAL_UPLOAD_DIR = os.environ.get("MXR_UPLOAD_DIR", os.path.join(os.getcwd(), ".uploads", "posts"))

async def _maybe_shutdown(agent):
    if not agent:
        return
    
    for name in ("shutdown", "stop", "close"):
        if hasattr(agent, name):
            fn = getattr(agent, name)
            if asyncio.iscoroutinefunction(fn):
                await fn()
            else:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, fn)
            return



class AI_agents(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain", "input_image"]

    def __init__(self, 
        agent_id: str | UUID, 
        access_token: str = None, 
        customer_id: str = None, 
        crm: str = None, 
        channel: str = None, 
        customer_name: str = None,
        business_id: str | UUID = None,
    ):
        super().__init__(access_token = access_token, agent_id = agent_id, customer_id = customer_id)
        self.crm = crm
        self.channel = channel
        self.customer_name = customer_name
        self.business_id = business_id
        self._initialized = False
        self._parse_tool_cached = None
        self._current_project_tools = []
        self._last_tools_used: List[dict] = []
        self._call_context: dict = {}
        self._agent_setup_lock = asyncio.Lock()
        self._last_system_instruction = None
        self._heavy_init_lock = asyncio.Lock()

        self.openai_client = None
        self.openai_wrapper = None
        self.qdrant = None
        self._heavy_inited = False
        self.mcp_memory = None
        self.mcp_rag = None

        self.collection = os.getenv("QDRANT_COLLECTION", "knowledge")
        self.vector_name = os.getenv("QDRANT_VECTOR_NAME", "text_dense")

    async def _heavy_init_if_needed(self):
        async with self._heavy_init_lock:
            if self._heavy_inited:
                return
    
            loop = asyncio.get_running_loop()
            openai_key = os.getenv("OPENAI_KEY")
            if not openai_key:
                logging.error("[agent.py] OPENAI_KEY not found in env")
                openai_key = None

            try:
                self.openai_client = AsyncOpenAI(api_key=openai_key) if openai_key else None
            except Exception:
                logging.exception("[AI_agent] failed to init openai client")
                self.openai_client = None

            try:
                if openai_key:
                    self.openai_wrapper = await loop.run_in_executor(None, lambda: OpenAIWrapper(api_key=openai_key))
                else:
                    self.openai_wrapper = None
            except Exception:
                logging.exception("[AI_agent]: failed to create OpenAIWrapper")
                self.openai_wrapper = None

            try:
                qdrant_url = os.getenv("QDRANT_URL")
                if qdrant_url:
                    self.qdrant = AsyncQdrantClient(url=qdrant_url)
                else:
                    self.qdrant = None
            except Exception:
                logging.exception("[AI_agent]: failed to create qdrant client")
                self.qdrant = None

            try:
                self.mcp_memory = await loop.run_in_executor(None, lambda: MemoryServer(agent_id=str(self.agent_id)))
            except Exception:
                logging.exception("[AI_agent]: failed to init MemoryServer; using stub")
                self.mcp_memory = None

            try:
                self.mcp_rag = await loop.run_in_executor(None, lambda: RAGServer())
            except Exception:
                logging.exception("[AI_agent]: failed to init RAGServer; using stub")
                self.mcp_rag = None

            self._heavy_inited = True


    async def initialize(self):
        """Загружает конфиг агента из БД."""
        try:
            cfg = await get_agent_config(str(self.agent_id))
            if cfg:
                return cfg
        except Exception:
            logging.exception("sqlite lookup failed, falling back to DB")
        raise ValueError(f"Агент с ID {self.agent_id} не найден")
    

    async def agents_setup(self, all_project_tools = None, system_instruction: str = None):
        await self._heavy_init_if_needed()
        cfg = await self.initialize()
        if not cfg:
            return
        
        TOOLS = []
        MCP = [x for x in (self.mcp_memory, self.mcp_rag) if x is not None]

        # logging.info(f"\nЗапускаем AI-агента {AGENT_NAME} с ролью {AGENT_ROLE} и инструкцией:\n\n{system_instruction}")

        # Создаем AI-агента
        self.AI_agent = Agent(
            name = f"{cfg.get('agent_name')}",
            instructions = system_instruction,
            model = "gpt-5-nano", 
            tools = TOOLS,
            mcp_servers = MCP,
            model_settings = ModelSettings(
                reasoning = {"effort": "medium"},
                verbosity = "low",
            )
        )
        return self.AI_agent


    async def ensure_initialized(self, all_project_tools = None, system_instruction = None):
        """Гарантирует, что AI_agent и связанные инструменты инициализированы.
        Делает setup под lock - предотвращает дубликаты и race condition.
        Если all_project_tools передан, проверяет изменение набора инструментов
        и переинициализирует агент при необходимости.
        """
        def _normalize_tools_list(x):
            if not x:
                return []
            if isinstance(x, str):
                try:
                    parsed = json.loads(x)
                    if isinstance(parsed, (list, tuple)):
                        return [str(t) for t in parsed]
                except Exception:
                    return [s.strip() for s in x.split(",") if s.strip()]
            if isinstance(x, (list, tuple, set)):
                return [str(t) for t in x]
            return [str(x)]

        incoming_tools = _normalize_tools_list(all_project_tools)

        async with self._agent_setup_lock:
            try:
                norm = lambda s: "".join(ch for ch in str(s).lower() if ch.isalnum())
                cur_tools = getattr(self, "_current_project_tools", []) or []
                incoming_norm_tools = set(map(norm, incoming_tools))
                cur_norm_tools = set(map(norm, cur_tools))

                norm_sys = (system_instruction or "").strip()
                prev_sys = (self._last_system_instruction or "").strip()

                # Если уже инициализирован и и инструменты и system_instruction не изменились — ничего не делаем
                if self._initialized and incoming_norm_tools == cur_norm_tools and norm_sys == prev_sys:
                    return

                # Если инициализировано, но либо инструменты, либо system_instruction изменились — остановим старого агента
                if self._initialized and (incoming_norm_tools != cur_norm_tools or norm_sys != prev_sys):
                    logging.info("[ensure_initialized] Инструменты/инструкция изменились, отключаем старого AI_agent")
                    try:
                        try:
                            if hasattr(self, "AI_agent"):
                                await _maybe_shutdown(self.AI_agent)
                        except Exception:
                            logging.exception("...Не удалось завершить работу старого AI_agent")
                    except Exception:
                        logging.exception("[ensure_initialized] Не удалось завершить работу старого AI_agent")
                        
                logging.info("[ensure_initialized] Запускаем agents_setup для агента %s", self.agent_id)

                # Запускаем AI-агента
                self.AI_agent = await self.agents_setup(all_project_tools = incoming_tools, system_instruction = system_instruction)
                if not self.AI_agent:
                    logging.error("[ensure_initialized] agents_setup returned falsy AI_agent for %s", self.agent_id)
                    self._initialized = False
                    raise RuntimeError("agents_setup failed to initialize AI_agent")
                self._initialized = True
                self._current_project_tools = incoming_tools
                self._last_tools_used = []
                self._last_system_instruction = norm_sys
                logging.info("[ensure_initialized] Завершена настройка AI-агента %s", self.agent_id)
            except Exception:
                logging.exception("[ensure_initialized] Ошибка agents_setup")
                self._initialized = False
                raise


    async def invoke_for_user_agent(self, 
        user_message: str, 
        business_id: str | UUID,
        business_name: str,
        agent_id: str | UUID, 
        thread_id: str | UUID,
        customer_id: str, 
        project_id: str = None,
        attachments: Optional[List[str]] = None, 
        files_meta: Optional[List[str]] = None,
        knowledge_options: dict = None,
        all_project_tools: dict = None,
        system_instruction: str = None,
    ) -> str:
        """Вызов AI-агента 
        для оценки запроса пользователя
        """
        try:
            # ИНИЦИАЛИЗАЦИЯ АГЕНТА
            await asyncio.wait_for(self.ensure_initialized(all_project_tools=all_project_tools, system_instruction=system_instruction), timeout=25)
        except asyncio.TimeoutError:
            logging.error("ensure_initialized timed out for agent %s (business=%s, customer=%s)", self.agent_id, business_id, customer_id)
        except Exception:
            logging.exception("ensure_initialized failed for agent %s", self.agent_id)

        incoming_tools = getattr(self, "_current_project_tools", []) or []

        try:
            self._last_tools_used = []
            self._current_project_tools = incoming_tools
        except Exception:
            logging.exception("Failed to update _current_project_tools after ensure_initialized")

        history = []

        # Обработка истории
        input_messages: List[Dict] = []
        async with httpx.AsyncClient(timeout=15.0) as client:
            for rec in history:
                raw_msg = rec.get("customer_message")
                if raw_msg:
                    parsed = None
                    try:
                        parsed = json.loads(raw_msg)
                    except json.JSONDecodeError:
                        parsed = raw_msg
                        
                    # Нормализуем любую структуру в dict с role/content
                    norm = _normalize_to_role_content(parsed)
                    text = norm["content"]
                    if text:
                        input_messages.append({"role": "user", "content": text})

                    for att in norm.get("attachments", []):
                        url = att.get("payload", {}).get("url")
                        if att.get("type") == "image" and url:
                            try:
                                resp = await client.get(url)
                                resp.raise_for_status()
                                b64 = base64.b64encode(resp.content).decode()
                                input_messages.append({
                                    "role": "user",
                                    "content": [{"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}"}]
                                })
                            except Exception as e:
                                logging.error(f"Ошибка при загрузке {url}: {e}")

                # Прошлые ответы ассистента / бизнеса из истории диалога
                val = rec.get("assistant_response") or rec.get("business_response")
                if val:
                    parsed = None
                    try:
                        parsed = json.loads(val)
                    except json.JSONDecodeError:
                        parsed = val
                    norm = _normalize_to_role_content(parsed)
                    text = norm.get("content")
                    if text:
                        input_messages.append({"role": "assistant", "content": text})

        # Текущие изображения
        if attachments:
            imgs = []
            async with httpx.AsyncClient(timeout=30.0) as client:
                for item in attachments:
                    try:
                        # нормализуем вход: dict или str
                        if isinstance(item, dict):
                            url_candidate = item.get("url") or item.get("payload") or item.get("id") or ""
                        else:
                            url_candidate = item or ""

                        if not isinstance(url_candidate, str) or not url_candidate:
                            logging.warning("Skipping non-string/empty attachment: %r", item)
                            continue

                        # если это data URI — используем как есть
                        if url_candidate.startswith("data:"):
                            imgs.append({"type": "input_image", "image_url": url_candidate})
                            logging.info("Attachment is data URI, added (len=%d)", len(url_candidate))
                            continue

                        # Попробуем локальную файловую систему при относительном пути
                        if url_candidate.startswith("/"):
                            # Ожидаем, что относительный URL вида '/uploads_posts/posts/<filename>'
                            # попадает в LOCAL_UPLOAD_DIR — пробуем найти файл на диске
                            filename = url_candidate.split("/")[-1]
                            local_path = os.path.join(LOCAL_UPLOAD_DIR, filename)
                            if os.path.exists(local_path):
                                try:
                                    with open(local_path, "rb") as f:
                                        content = f.read()
                                    mime = "image/jpeg"

                                    # попытка угадать mime по расширению
                                    import mimetypes
                                    guessed = mimetypes.guess_type(local_path)[0]
                                    if guessed:
                                        mime = guessed
                                    b64 = base64.b64encode(content).decode("ascii")
                                    data_uri = f"data:{mime};base64,{b64}"
                                    imgs.append({"type": "input_image", "image_url": data_uri})
                                    logging.info("Read local attachment %s (bytes=%d mime=%s b64_len=%d)", local_path, len(content), mime, len(b64))
                                    continue
                                except Exception as e:
                                    logging.exception("Failed to read local file %s: %s", local_path, e)
                            # если локального файла нет — попытаемся сделать абсолютный URL через PUBLIC_BASE
                            if PUBLIC_BASE:
                                fetch_url = urljoin(PUBLIC_BASE + "/", url_candidate.lstrip("/"))
                            else:
                                # Ничего не можем сделать корректно — логируем и пропускаем
                                logging.error("Relative URL %s but MXR_PUBLIC_BASE_URL not set and local file %s not found; skipping", url_candidate, local_path)
                                continue
                        else:
                            # абсолютный URL (http/https)
                            if url_candidate.startswith("http://") or url_candidate.startswith("https://"):
                                fetch_url = url_candidate
                            else:
                                # неявная схема (например "example.com/foo") — принудительно дополняем PUBLIC_BASE если есть
                                if PUBLIC_BASE:
                                    fetch_url = urljoin(PUBLIC_BASE + "/", url_candidate.lstrip("/"))
                                else:
                                    logging.error("Attachment url %s missing scheme and PUBLIC_BASE not set; skipping", url_candidate)
                                    continue

                        # Теперь выполняем HTTP fetch
                        logging.info("Fetching attachment for agent: %s", fetch_url)
                        resp = await client.get(fetch_url, follow_redirects=True)
                        resp.raise_for_status()
                        content = resp.content
                        if len(content) > 5_000_000:
                            logging.warning("Attachment too large, skipping: %s size=%d", fetch_url, len(content))
                            continue

                        mime = resp.headers.get("content-type") or "image/jpeg"
                        b64 = base64.b64encode(content).decode("ascii")
                        data_uri = f"data:{mime};base64,{b64}"
                        imgs.append({"type": "input_image", "image_url": data_uri})
                        logging.info("Fetched and encoded %s (bytes=%d mime=%s b64_len=%d)", fetch_url, len(content), mime, len(b64))
                    except Exception as e:
                        logging.exception("Failed to fetch/encode attachment %r: %s", item, e)

            if imgs:
                input_messages.append({"role": "user", "content": imgs})
                logging.info("invoke_for_user: appended %d images to input_messages", len(imgs))


        # files_meta может быть либо list of urls, либо list of dicts (id/url/mime/preview)
        if files_meta:
            for f in files_meta:
                if isinstance(f, str):
                    preview_text = ""
                    try:
                        filename = f.split("/")[-1]
                        preview_text = f"Файл {filename}. Полный текст доступен через инструмент Parse-Document('{f}')."
                    except Exception:
                        preview_text = f"Файл {f}. Вызовите Parse-Document('{f}') для подробного разбора."
                    input_messages.append({"role":"user", "content": preview_text})
                elif isinstance(f, dict):
                    url = f.get("url") or f.get("id") or str(f)
                    preview = f.get("preview_text") or ""
                    short = preview if preview else f"Файл {url.split('/')[-1]} ({f.get('mime')}). Полный контент: Parse-Document('{url}')"
                    input_messages.append({"role":"user", "content": short})

        # Текущее сообщение
        if user_message and user_message.strip():
            input_messages.append({"role": "user", "content": user_message})

        # Обрезаем историю диалога
        if len(input_messages) > 250:
            input_messages = input_messages[-250:]

        self._call_context = {
            "business_id": str(business_id) if business_id is not None else None,
            "customer_id": str(customer_id) if customer_id is not None else None,
            "project_id": str(project_id) if project_id is not None else None
        }

        # Если агент не инициализирован - возвращаем ошибку
        if not getattr(self, "AI_agent", None) or not getattr(self, "_initialized", False):
            logging.error(
                "[invoke_for_user] AI_agent не инициализирован для agent_id=%s business=%s customer=%s", self.agent_id, business_id, customer_id,
            )
            raise RuntimeError("AI agent not initialized; call ensure_initialized() before invoking the agent")

        def summarize_input_msgs(msgs):
            s = []
            for m in msgs:
                try:
                    c = m.get("content")
                    if isinstance(c, list):
                        imgs = [x for x in c if isinstance(x, dict) and x.get("type") == "input_image"]
                        if imgs:
                            s.append(f"role={m.get('role')} imgs={len(imgs)} sizes={[len(i.get('image_url') or '') for i in imgs]}")
                        else:
                            s.append(f"role={m.get('role')} text_len={len(str(c))}")
                    else:
                        s.append(f"role={m.get('role')} text_len={len(str(c))}")
                except Exception:
                    s.append("role=unknown")
            return "; ".join(s)

        logging.info("Runner.run input summary: %s", summarize_input_msgs(input_messages))

        try:
            result = await Runner.run(self.AI_agent, input=input_messages, context=self.mcp_memory)
            if result is None:
                raise RuntimeError("Runner.run returned None")
            final_output = getattr(result, "final_output", None) or getattr(result, "content", None) or str(result)
        finally:
            self._call_context = {}


        def _normalize_tool_meta(raw: dict) -> dict:
            try:
                base_type = raw.get("type") or ""
                rid = raw.get("id") or raw.get("tool") or f"t_{int(time.time())}"
                tool_name = (raw.get("tool") or "").strip()
                title = raw.get("title") or tool_name or base_type
                text = raw.get("text") or ""
                created_at = raw.get("created_at") or raw.get("_pinned_at") or datetime.now(timezone.utc).isoformat()

                if raw.get("id"):
                    stable_id = str(raw.get("id"))
                else:
                    k = f"{base_type}_{tool_name}".lower()
                    stable_id = "t_" + re.sub(r'[^a-z0-9]+', '_', k).strip('_')
                return {
                    "id": stable_id,
                    "tool": tool_name,
                    "type": base_type,
                    "icon": raw.get("icon") or None,
                    "title": title,
                    "text": text if isinstance(text, str) else json.dumps(text, ensure_ascii=False),
                    "created_at": created_at
                }
            except Exception:
                logging.exception("normalize_tool_meta failed for raw=%r", raw)
                return {"id": f"t_err_{int(time.time())}", "tool": str(raw.get("tool") or ""), "type": raw.get("type") or "", "title": raw.get("title") or "", "text": str(raw.get("text") or "")}

        try:
            tools_list = []
            for t in (self._last_tools_used or []):
                tools_list.append(_normalize_tool_meta(t))
            seen = {}
            for t in tools_list:
                seen[t["id"]] = t
            tools_list = list(seen.values())
        except Exception:
            logging.exception("Failed to normalize last_tools_used")
            tools_list = []

        return {"final_output": final_output, "tools": tools_list}