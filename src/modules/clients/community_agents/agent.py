# src/modules/clients/community_agents/agent.py

import os
import json
import httpx
import base64
import logging
import asyncio
from uuid import UUID
from agents import Runner
from openai import AsyncOpenAI
from types import SimpleNamespace
from typing import Dict, List, Optional
from qdrant_client import AsyncQdrantClient

from src.server.mcp.mcp_rag import RAGServer
from src.modules.bots.agent_role import agent_role
from src.server.mcp.mcp_memory import MemoryServer
from src.modules.base.utils.openai_client import OpenAIWrapper
from src.modules.bots.foryouflowers.subagents import OpenAIAgents
from src.database.db_queries_history import _normalize_to_role_content
from src.modules.clients.community_agents.agent_store_sqlite import get_agent_config_sync

from src.modules.clients.community_agents.create_agents import create_agent
from src.modules.clients.business_platform.controllers.agent_instructions import agent_instruction

class AI_agents(OpenAIAgents):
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
        self._call_context: dict = {}
        self._agent_setup_lock = asyncio.Lock()

        openai_key = os.getenv("OPENAI_KEY")
        if not openai_key:
            raise ValueError("[agent.py] OPENAI_KEY не найден в .env файле!")
        self.openai_client = AsyncOpenAI(api_key=openai_key)

        try:
            self.openai_wrapper = OpenAIWrapper(api_key=openai_key)
            logging.info("[AI_agent] OpenAIWrapper created")
        except Exception:
            logging.exception("[AI_agent]: failed to create OpenAIWrapper")
            self.openai_wrapper = None

        try:
            qdrant_url = os.getenv("QDRANT_URL")
            if qdrant_url:
                try:
                    self.qdrant = AsyncQdrantClient(url=qdrant_url)
                    logging.info("[AI_agent]: created local AsyncQdrantClient (from env)")
                except Exception:
                    logging.exception("[AI_agent]: failed to create AsyncQdrantClient from env")
                    self.qdrant = None
            else:
                self.qdrant = None
        except Exception:
            logging.exception("[AI_agent]: unexpected error creating qdrant client")
            self.qdrant = None
    
        try:
            self.mcp_memory = MemoryServer(agent_id=str(agent_id))
        except Exception:
            logging.exception("[AI_agent]: failed to init MemoryServer, using stub")
            self.mcp_memory = None

        try:
            self.mcp_rag = RAGServer()
        except Exception:
            self.mcp_rag = None

        self.collection = os.getenv("QDRANT_COLLECTION", "knowledge")
        self.vector_name = os.getenv("QDRANT_VECTOR_NAME", "text_dense")


    async def initialize(self):
        loop = asyncio.get_running_loop()
        try:
            cfg = await loop.run_in_executor(None, get_agent_config_sync, str(self.agent_id))
            if cfg:
                return cfg
        except Exception:
            logging.exception("sqlite lookup failed, falling back to DB")
        raise ValueError(f"Агент с ID {self.agent_id} не найден")
    

    async def agents_setup(self):
        cfg = await self.initialize()
        if not cfg:
            return
        
        business_id = cfg.get('business_id')

        AGENT_NAME = cfg.get('agent_name')
        AGENT_ROLE = cfg.get('agent_role')
        AGENT_INSTR = await agent_instruction(business_id, self.agent_id, cfg)
        logging.info(f"\n=== [agents_setup] {AGENT_ROLE} - {AGENT_NAME}: {self.agent_id} ===\n")
        
        tools = [create_agent]
        reg_names = [getattr(t, "name", None) or getattr(t, "__name__", None) for t in tools]
        logging.info("Зарегистрированные имена инструментов для AI-агента: %r", reg_names)

        instruction = AGENT_INSTR
        # кешируем instruction для последующего использования в invoke_for_user_agent
        try:
            # сохраняем текст инструкции в экземпляре
            self.persona_instruction = instruction if isinstance(instruction, str) else (str(instruction) if instruction is not None else "")
        except Exception:
            self.persona_instruction = ""

        mcp = [x for x in (self.mcp_memory, self.mcp_rag) if x is not None]

        model = "gpt-5-nano"

        # Создаем AI-агента
        self.AI_agent = await agent_role(
            name = AGENT_NAME,
            role = AGENT_ROLE,
            model = model, 
            instruction = instruction,
            tools = tools,
            mcp = mcp
        )
        return self.AI_agent


    async def ensure_initialized(self, all_project_tools=None, timeout: float | None = None):
        """Гарантирует, что AI_agent и связанные инструменты инициализированы.
        Делает setup под lock - предотвращает дубликаты и race condition.
        Если all_project_tools передан, проверяет изменение набора инструментов
        и переинициализирует агент при необходимости.
        """
        # Нормализатор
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

                # Если уже инициализировано и инструменты совпадают - ничего не делаем
                if self._initialized and set(map(norm, incoming_tools)) == set(map(norm, cur_tools)):
                    return

                # Если уже инициализировано, но инструменты изменились - остановим текущий агент
                if self._initialized and set(map(norm, incoming_tools)) != set(map(norm, cur_tools)):
                    logging.info("[ensure_initialized] Инструменты изменились, отключаем старого AI_agent")
                    try:
                        if hasattr(self, "AI_agent") and hasattr(self.AI_agent, "shutdown"):
                            await self.AI_agent.shutdown()
                    except Exception:
                        logging.exception("[ensure_initialized] Не удалось завершить работу старого AI_agent")

                logging.info("[ensure_initialized] Запускаем agents_setup для агента %s", self.agent_id)

                # Запускаем AI-агента
                self.AI_agent = await self.agents_setup()
                self._initialized = True
                self._current_project_tools = incoming_tools
                self._last_tools_used = []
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
        meta: dict = None
    ) -> str:
        """Вызов AI-агента 
        для общения с пользователем
        """
        history = []

        # try:
        #     # Загружаем историю диалога из MCP-памяти
        #     tool_result = await self.mcp_memory.call_tool(
        #         "get_memory", {
        #             "business_id": str(business_id),
        #             "business_name": business_name,
        #             "agent_id": str(agent_id), 
        #             "thread_id": str(thread_id),
        #             "customer_id": str(customer_id),
        #             "project_id": str(project_id)
        #         }
        #     )
        # except Exception:
        #     logging.exception("mcp_memory.get_memory failed, falling back to empty history")
        #     tool_result = SimpleNamespace(content=[SimpleNamespace(text='[]')])

        # Преобразуем в список
        # raw = tool_result.content[0].text or '[]'
        # try:
        #     history_all = json.loads(raw)
        # except json.JSONDecodeError:
        #     history_all = []
        # history = [
        #     rec for rec in history_all
        #     if rec.get("customer_message") or rec.get("assistant_response") or rec.get("business_response")
        # ]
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
            async with httpx.AsyncClient(timeout=15.0) as client:
                for url in attachments:
                    try:
                        if isinstance(url, str) and url.startswith("data:"):
                            imgs.append({"type": "input_image", "image_url": url})
                            continue

                        # Обычный HTTP / HTTPS URL
                        resp = await client.get(url, follow_redirects=True)
                        resp.raise_for_status()
                        if int(resp.headers.get("content-length", 0)) > 5_000_000:
                            raise ValueError("file too large")
    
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

        self._call_context = {
            "business_id": str(business_id) if business_id is not None else None,
            "customer_id": str(customer_id) if customer_id is not None else None,
            "project_id": str(project_id) if project_id is not None else None
        }

        try:
            await asyncio.wait_for(self.ensure_initialized(all_project_tools), timeout=25)
        except Exception:
            logging.exception("ensure_initialized failed or timed out")

        try:
            sys_instr = None
            if system_instruction and isinstance(system_instruction, str) and system_instruction.strip():
                sys_instr = system_instruction.strip()
            elif getattr(self, "persona_instruction", None):
                sys_instr = str(self.persona_instruction).strip()

            if sys_instr:
                existing_systems = [m for m in input_messages if m.get("role") == "system" and sys_instr in str(m.get("content",""))]
                if not existing_systems:
                    input_messages.insert(0, {"role": "system", "content": sys_instr})
        except Exception:
            logging.exception("Failed to attach system instruction to input_messages")

        try:
            result = await Runner.run(self.AI_agent, input=input_messages, context=self.mcp_memory)
        except Exception:
            logging.exception("Runner.run failed")
            raise
        finally:
            self._call_context = {}

        return result.final_output