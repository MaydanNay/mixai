# src/modules/bots/agent.py

import asyncio
import os
import time
import json
import httpx
import base64
import logging
from uuid import UUID
from typing import Dict, List, Optional
from agents import Agent, Runner, Tool, function_tool

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient, models as q_models

from src.database.db_connection import db_conn
from src.modules.qdrant.search_utils import search_and_fetch_db
from src.modules.bots.foryouflowers.subagents import OpenAIAgents
from src.modules.bots.tools.parse_tool import make_parse_document_tool
from src.database.db_queries_history import _normalize_to_role_content
from src.modules.clients.business_platform.controllers.agent_instructions import agent_instruction, get_business_product

from src.server.mcp.mcp_rag import RAGServer
from src.server.mcp.mcp_memory import MemoryServer
from src.modules.base.utils.openai_client import OpenAIWrapper

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain", "input_image"]

    def __init__(self, 
        agent_id: str | UUID, 
        access_token: str = None, 
        customer_id: str = None, 
        crm: str = None, 
        channel: str = None, 
        customer_name: str = None,
        business_id: str | UUID = None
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

        openai_key = os.getenv("OPENAI_KEY")
        if not openai_key:
            raise ValueError("[agent.py] OPENAI_KEY не найден в .env файле!")
        self.openai_client = AsyncOpenAI(api_key=openai_key)

        # --- init reliable OpenAI wrapper ---
        try:
            openai_key = os.getenv("OPENAI_KEY")
            self.openai_wrapper = OpenAIWrapper(api_key=openai_key)
            logging.info("AI_consultant: OpenAIWrapper created")
        except Exception:
            logging.exception("AI_consultant: failed to create OpenAIWrapper")
            self.openai_wrapper = None

        # --- init reliable qdrant client ---
        try:
            qdrant_url = os.getenv("QDRANT_URL")
            if qdrant_url:
                try:
                    self.qdrant = AsyncQdrantClient(url=qdrant_url)
                    logging.info("AI_consultant: created local AsyncQdrantClient (from env)")
                except Exception:
                    logging.exception("AI_consultant: failed to create AsyncQdrantClient from env")
                    self.qdrant = None
            else:
                self.qdrant = None
        except Exception:
            logging.exception("AI_consultant: unexpected error creating qdrant client")
            self.qdrant = None

        # MCP memory server instance
        try:
            self.mcp_memory = MemoryServer(agent_id=str(agent_id))
        except Exception:
            self.mcp_memory = None

        # MCP RAG server instance
        try:
            self.mcp_rag = RAGServer()
        except Exception:
            self.mcp_rag = None

        self.collection = os.getenv("QDRANT_COLLECTION", "knowledge")
        self.vector_name = os.getenv("QDRANT_VECTOR_NAME", "text_dense")
        # self.sparse_embedder = SparseTextEmbedding(model_name="prithivida/Splade_PP_en_v1")

    # helper
    def _register_tool_use(self, info: dict):
        try:
            entry = {
                "id": str(info.get("id")) if isinstance(info, dict) and info.get("id") is not None else f"tool_{len(self._last_tools_used)+1}",
                "tool": info.get("tool") if isinstance(info, dict) else str(info),
                "title": info.get("title", "") if isinstance(info, dict) else "",
                "text": info.get("text", "") if isinstance(info, dict) else ""
            }
            # keep short list (avoid mem growth)
            self._last_tools_used.append(entry)
            if len(self._last_tools_used) > 20:
                self._last_tools_used = self._last_tools_used[-20:]
        except Exception:
            logging.exception("_register_tool_use failed")

    def _wrap_and_register(self, fn, tool_name: str):
        """Возвращает wrapper-функцию, декорированную function_tool, которая вызывает
        оригинальную функцию и регистрирует краткий summary в self._last_tools_used.
        """
        async def _callable(*args, **kwargs):
            try:
                # вызвать оригинал (поддерживаем sync/async)
                if asyncio.iscoroutinefunction(fn):
                    res = await fn(*args, **kwargs)
                else:
                    res = fn(*args, **kwargs)
                # сформировать читаемый текст (короткий)
                text = res if isinstance(res, str) else json.dumps(res, ensure_ascii=False)[:2000]
                meta = {"id": f"{tool_name}_{int(time.time())}", "tool": tool_name, "title": getattr(fn, "__name__", tool_name), "text": text}
                try:
                    self._register_tool_use(meta)
                except Exception:
                    logging.exception("failed to register tool use")
                return res
            except Exception as e:
                try:
                    self._register_tool_use({"id": f"{tool_name}_err_{int(time.time())}", "tool": tool_name, "title": tool_name, "text": f"error: {e}"})
                except Exception:
                    logging.exception("failed to register tool error")
                raise

        # вернуть уже задекорированный function_tool для Agent.tools
        return function_tool(name_override=tool_name, description_override=f"wrapped {tool_name}")(_callable)


    async def initialize(self):
        if self.business_id:
            rows = await db_conn.execute_query("""
                SELECT * FROM bots.agent_configs 
                WHERE business_id = $1 AND agent_id = $2
            """, params=(str(self.business_id), str(self.agent_id)))
        else:
            rows = await db_conn.execute_query("""
                SELECT * FROM bots.agent_configs 
                WHERE agent_id = $1
            """, params=(str(self.agent_id),))
        if not rows:
            raise ValueError(f"Агент с ID {self.agent_id} не найден")
        return rows[0]
    

    async def agents_setup(self):
        tools = []
        cfg = await self.initialize()
        business_id = cfg.get('business_id')

        # Проверяем доступ к mixlink_shop
        has_shop = bool(cfg.get("is_access_get_shop"))
        RAG_SHOP = ""
        PRODUCTS = ""
        if has_shop:
            logging.info(f"\n\n\nДоступ к онлайн-магазину есть\n\n\n")
            # prod_json = await get_business_product(business_id)
            # PRODUCTS = f"**Доступные товары:**\n```json\n{prod_json}\n```"
            RAG_SHOP = (
                "RAG_SHOP: Когда нужно предоставить клиенту список продуктов, "
                "сначала вызывай инструмент Shop-Retriever с коротким запросом, "
                "а потом включай полученный текст в ответ."
            )

        # ---- Knowledge-Retriever tool ----
        @function_tool(
            name_override="Knowledge-Retriever",
            description_override="Ищет релевантные фрагменты знаний агента и возвращает JSON со списком {source_id, title, text, score}")
        async def knowledge_retriever(query: str, k: int = 5, selected_ids: Optional[str] = None) -> str:
            logging.info(f"[Knowledge-Retriever] query={query!r} k={k} selected_ids={selected_ids!r}")
            
            # Нормализация selected_ids
            allowed = None
            if selected_ids:
                if isinstance(selected_ids, (list, tuple)):
                    allowed = [str(x) for x in selected_ids]
                else:
                    try:
                        allowed = json.loads(selected_ids)
                        if not isinstance(allowed, (list, tuple)):
                            allowed = [str(allowed)]
                        else:
                            allowed = [str(x) for x in allowed]
                    except Exception:
                        allowed = [s.strip() for s in str(selected_ids).split(",") if s.strip()]

            # 1) Try MCP server first (preferred)
            try:
                if getattr(self, "mcp_rag", None):
                    logging.info(f"=== Используем MCP RAG ===")
                    try:
                        params = {"business_id": str(business_id), "query": query, "k": int(k)}
                        if allowed:
                            params["selected_ids"] = allowed

                        res = await self.mcp_rag.call_tool("Knowledge-Retriever", params)
                        text = res.content[0].text if res and res.content else None
                        if text:
                            try:
                                parsed = json.loads(text)
                                return json.dumps(parsed, ensure_ascii=False)
                            except Exception:
                                return json.dumps({"ok": True, "sources": [], "text": text}, ensure_ascii=False)
                    except Exception:
                        logging.exception("[Knowledge-Retriever] MCP call failed, falling back to local search")
            except Exception:
                logging

            # 2) Fallback to local qdrant search
            try:
                if not self.qdrant or not self.openai_wrapper:
                    logging.warning("[Knowledge-Retriever] missing qdrant or openai_wrapper: qdrant=%r openai_wrapper=%r", bool(self.qdrant), bool(self.openai_wrapper))
                    chunks = []
                else:
                    raw_hits = await search_and_fetch_db(
                        qdrant = self.qdrant,
                        openai_wrapper = self.openai_wrapper,
                        db = db_conn,
                        owner_id = str(business_id),
                        query = query,
                        allowed_source_ids = allowed,
                        topn = int(k)
                    )
                    logging.info(f"[Knowledge-Retriever] raw_hits count={len(raw_hits)}")
                    
                    # Преобразовать в формат, который ожидает остальной код: список {source_id, title, text, score}
                    chunks = []
                    for h in raw_hits:
                        payload = h.get("payload") or {}
                        dbrec = h.get("db")
                        preview = h.get("text_preview") or (payload.get("text_preview") or "")
                        title = ""
                        if isinstance(dbrec, dict):
                            title = dbrec.get("title") or ""
                            title = title or payload.get("title") or ""

                        chunks.append({
                            "source_id": payload.get("source_id") or h.get("id"),
                            "title": title,
                            "text": preview,
                            "score": float(h["score"]) if h.get("score") is not None else None,
                            "payload": payload,
                            "db": dbrec
                        })
            except Exception:
                logging.exception("[Knowledge-Retriever] search failed")
                chunks = []

            try:
                summary = {"id": f"kr_{int(time.time())}", "tool": "Knowledge-Retriever", "title": "Knowledge-Retriever", "text": f"query={query!r} k={k}"}
                self._register_tool_use(summary)
            except Exception:
                logging.exception("failed to register knowledge_retriever use")

            return json.dumps({"ok": True, "sources": chunks}, ensure_ascii=False)
        

        @function_tool(
            name_override="Project-Tools",
            description_override="Возвращает список доступных инструментов для текущего проекта (заглушка)"
        )
        async def project_tools(project_id: Optional[str] = None) -> str:
            tools_list = []
            try:
                pid = project_id or None
                if pid:
                    rows = await db_conn.execute_query("""
                        SELECT meta 
                        FROM bots.projects 
                        WHERE business_id = $1 AND project_id = $2 
                        LIMIT 1
                    """, params=(business_id, str(pid)), fetch=True)
                    if rows:
                        meta = rows[0].get("meta") or {}
                        if isinstance(meta, str):
                            try:
                                meta = json.loads(meta)
                            except Exception:
                                meta = {}
                        ptools = meta.get("tools") or []
                        if isinstance(ptools, str):
                            try:
                                ptools = json.loads(ptools)
                            except Exception:
                                ptools = [ptools] if ptools else []
                        tools_list = ptools
            except Exception:
                logging.exception("[Project-Tools] failed to read DB")
                tools_list = []

            # register call (stub)
            try:
                self._register_tool_use({"id": f"projtools_{int(time.time())}", "tool": "Project-Tools", "title": "Project Tools", "text": json.dumps(tools_list, ensure_ascii=False)})
            except Exception:
                logging.exception("failed to register project_tools use")

            return json.dumps({"ok": True, "tools": tools_list}, ensure_ascii=False)
        
        tools.append(knowledge_retriever)
        tools.append(project_tools)

        RAG = f"""\n{RAG_SHOP}\n"""
        RAG = """
            Если тебе нужно предоставить фактическую информацию, документы или цитаты из знаний агента - сначала вызови инструмент `Knowledge-Retriever(query, k)` с коротким запросом.
            - Используй только те фрагменты, которые вернул инструмент.
            - При каждой конкретной фактической ссылке добавляй [source_id: <id>] прямо в текст ответа.
            - Если релевантность результатов низкая (score плохой) - честно скажи, что данных недостаточно.
        """
        AGENT_NAME = cfg.get('agent_name')
        AGENT_ROLE = cfg.get('agent_role')
        logging.info(f"\n=== [agents_setup]  {AGENT_ROLE} - {AGENT_NAME}: {self.agent_id} ===\n")
        
        AGENT_INSTR = await agent_instruction(business_id, self.agent_id, cfg)

        # Генератор AI-агента
        if AGENT_ROLE == "Главный AI-агент":
            self.AIconsultant = Agent(
                name = f"AI-помощник {AGENT_NAME}",
                instructions = RAG,
                model = "gpt-4o-mini",
                tools = tools,
                mcp_servers = [self.mcp_memory, self.mcp_rag],
            )
        
        elif AGENT_ROLE == "AI-консультант":
            self.AIconsultant = Agent(
                name = f"AI-консультант {AGENT_NAME}",
                instructions = AGENT_INSTR + RAG,
                model = "gpt-4o-mini",
                tools = tools,
                mcp_servers = [self.mcp_memory, self.mcp_rag],
            )
            
        elif AGENT_ROLE == "AI-продавец":
            self.AIconsultant = Agent(
                name = f"AI-продавец {AGENT_NAME}",
                instructions = AGENT_INSTR + RAG,
                model = "gpt-4o-mini",
                tools = tools,
                mcp_servers = [self.mcp_memory, self.mcp_rag],
            )

        elif AGENT_ROLE == "AI-рекрутер":
            if self._parse_tool_cached is None:
                self._parse_tool_cached = make_parse_document_tool(function_tool)

            tools.append(self._parse_tool_cached)
            self.AIconsultant = Agent(
                name = f"AI-рекрутер {AGENT_NAME}",
                instructions = AGENT_INSTR + RAG + 'Входящие файлы: если в диалоге указано, что есть файлы - они представлены как короткие превью с метаданными (url, mime, size, preview). Если тебе нужен полный текст/таблица/структура файла - вызови инструмент Parse-Document(url) и он вернёт JSON с полем "text" и "tables". Используй этот инструмент только если нужно отвечать точно или обрабатывать таблицы.',
                model = "gpt-4o-mini",
                tools = tools,
                mcp_servers = [self.mcp_memory, self.mcp_rag],
            )
        # logging.info(f"[agents_setup] Подключённые инструменты: {[tool.name for tool in tools]}")

        return self.AIconsultant


    async def invoke_for_user(self, 
        user_message: str, 
        business_id: str | UUID,
        business_name: str,
        agent_id: str | UUID, 
        thread_id: str | UUID,
        customer_id: str, 
        attachments: Optional[List[str]] = None, 
        files_meta: Optional[List[str]] = None,
        knowledge_options: dict = None
    ) -> str:
        """Вызов AI-агента 
        для общения с пользователем
        """
        if not self._initialized:
            self.AIconsultant = await self.agents_setup()
            self._initialized = True

        self._last_tools_used = []

        # в начале invoke_for_user, сразу после ensure _initialized
        if knowledge_options:
            self._current_project_tools = knowledge_options.get("tools_available") or []
        else:
            self._current_project_tools = []
        logging.info("[invoke_for_user] project tools for this call: %r", self._current_project_tools)

        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {
                "business_id": str(business_id),
                "business_name": business_name,
                "agent_id": str(agent_id), 
                "thread_id": str(thread_id),
                "customer_id": str(customer_id)
            }
        )

        # Преобразуем в список
        raw = tool_result.content[0].text or '[]'
        try:
            history_all = json.loads(raw)
        except json.JSONDecodeError:
            history_all = []
        history = [
            rec for rec in history_all
            if rec.get("customer_message") or rec.get("assistant_response") or rec.get("business_response")
        ]
        # logging.info(f"history {json.dumps(history, indent=4, ensure_ascii=False)}\n\n\n user_message: {user_message}\n\n\n")

        # Обработка истории
        input_messages: List[Dict] = []
        async with httpx.AsyncClient() as client:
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
            async with httpx.AsyncClient() as client:
                for url in attachments:
                    try:
                        if isinstance(url, str) and url.startswith("data:"):
                            imgs.append({"type": "input_image", "image_url": url})
                            continue

                        # Обычный HTTP / HTTPS URL
                        resp = await client.get(url)
                        resp.raise_for_status()
                        content = resp.content

                        # Попробуем определить mime
                        mime = resp.headers.get("content-type") or "image/jpeg"
                        b64 = base64.b64encode(content).decode("ascii")
                        data_uri = f"data:{mime};base64,{b64}"
                        imgs.append({"type": "input_image", "image_url": data_uri})
                    except Exception as e:
                        logging.error(f"Не удалось получить или закодировать {url}: {e}")
            if imgs:
                input_messages.append({"role": "user", "content": imgs})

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

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

        return result.final_output
    









    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта для общения с другими агентами по A2A
        """
        if not self._initialized:
            await self.agents_setup()

        # Загрузка памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id})

        # Построение истории
        if not tool_result.content:
            history = []
            logging.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
        else:
            raw = tool_result.content[0].text or ""
            if not raw.strip():
                history = []
            else:
                try:
                    history = json.loads(raw)
                except json.JSONDecodeError:
                    logging.warning(f"[Consultant.invoke] failed to parse memory JSON: {raw!r}, resetting history")
                    history = []

        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        # Собираем входящие сообщения
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 50:
            input_messages = input_messages[-50:]

        # Запускаем Runner
        try:
            result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)
        except Exception as e:
            logging.exception(f"[Consultant.invoke] Runner.run failed")
            raise

        # Сохранение истории
        await self.mcp_memory.call_tool(
            "save_memory", {
                "session_id": session_id,
                "customer_id": self.customer_id,
                "user_message": user_message,
                "assistant_message": result.final_output,
            }
        )
        return result.final_output