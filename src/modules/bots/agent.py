import os
import json
import httpx
import base64
import asyncio
import logging
from uuid import UUID
from typing import Dict, List, Optional
from agents import Agent, Runner, Tool, function_tool

from openai import AsyncOpenAI
from fastembed import SparseTextEmbedding
from qdrant_client import AsyncQdrantClient, models as q_models

from src.database.db_connection import db_conn
from src.modules.bots.tools.parse_tool import make_parse_document_tool
from src.modules.bots.foryouflowers.subagents import OpenAIAgents
from src.database.db_queries_history import _normalize_to_role_content
from src.modules.clients.business_platform.controllers.agent_instructions import agent_instruction, get_business_product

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

        openai_key = os.getenv("OPENAI_KEY")
        if not openai_key:
            raise ValueError("[agent.py] OPENAI_KEY не найден в .env файле!")
        self.openai_client = AsyncOpenAI(api_key=openai_key)

        self.qdrant = AsyncQdrantClient(
            url=os.getenv("QDRANT_URL"),
            api_key=os.getenv("QDRANT_API_KEY", None)
        )
        # self.collection = "mixlink_shop"
        self.collection = "agent_knowledge"
        self.sparse_embedder = SparseTextEmbedding(model_name="prithivida/Splade_PP_en_v1")


    async def hybrid_retrieve_chunks(self, query: str, top_k: int = 5) -> List[Dict]:
        """Возвращает список словарей: [{source_id, title, text_snippet, score}, ...]
        """
        logging.info(f"[hybrid_retrieve_chunks] Запрос: {query!r}, top_k={top_k}")

        # dense embedding
        resp = await self.openai_client.embeddings.create(model="text-embedding-3-small", input=query)
        dense_vec = resp.data[0].embedding
        user_filter = q_models.Filter(
            must=[q_models.FieldCondition(key="agent_id", match=q_models.MatchValue(value=str(self.agent_id)))]
        )

        try:
            result = await self.qdrant.search(
                collection_name=self.collection,
                query_vector=dense_vec,
                limit=top_k,
                query_filter=user_filter,
                with_payload=["text", "source_id", "title", "offset"]
            )
        except Exception as e:
            logging.exception("[hybrid_retrieve_chunks] qdrant.search failed")
            return []

        out = []
        for p in result:
            payload = p.payload or {}
            text = payload.get("text", "") or ""
            sid = payload.get("source_id") or payload.get("sourceId") or getattr(p, "id", None)
            title = payload.get("title") or ""
            score = getattr(p, "score", None)
            snippet = (text[:1000] + "...") if len(text) > 1000 else text
            out.append({
                "source_id": str(sid),
                "title": title,
                "text": snippet,
                "score": float(score) if score is not None else None,
                "offset": payload.get("offset"),
                "doc_id": payload.get("doc_id")
            })

        logging.info(f"[hybrid_retrieve_chunks] found {len(out)} chunks")
        return out

    # Сохраняем backward-совместимость - старая функция возвращает просто склеенный текст
    async def hybrid_retrieve(self, query: str, top_k: int = 5) -> str:
        chunks = await self.hybrid_retrieve_chunks(query, top_k=top_k)
        texts = [c.get("text","") for c in chunks]
        return "\n\n".join(texts)
    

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
        cfg = await self.initialize()
        business_id = cfg.get('business_id')

        # Проверяем доступ к онлайн-магазину
        RAG_SHOP = ""
        PRODUCTS = ""
        tools: List[Tool] = []
        
        # Проверяем доступ к mixlink_shop
        has_shop = bool(cfg.get("is_access_get_shop"))
        if has_shop:
            logging.info(f"\n\n\nДоступ к онлайн-магазину есть\n\n\n")
            # prod_json = await get_business_product(business_id)
            # PRODUCTS = f"**Доступные товары:**\n```json\n{prod_json}\n```"
            RAG_SHOP = (
                "RAG_SHOP: Когда нужно предоставить клиенту список продуктов, "
                "сначала вызывай инструмент Shop-Retriever с коротким запросом, "
                "а потом включай полученный текст в ответ."
            )

            # Определяем rag_retriever только если магазин доступен
            @function_tool(name_override="Shop-Retriever",
                description_override="Гибридный поиск по базе онлайн-магазина бизнеса (dense + sparse)")
            async def shop_retriever(query: str) -> str:
                logging.info(f"[Shop-Retriever] Инструмент вызван с query={query!r}")
                result = await Runner.run(self.hybrid_retrieve, query)
                logging.info(f"[Shop-Retriever] Результат: {result.final_output!r}")
                return result.final_output
            tools.append(shop_retriever)

        # ---- Knowledge-Retriever tool ----
        @function_tool(name_override="Knowledge-Retriever",
            description_override="Ищет релевантные фрагменты знаний агента (возвращает JSON с полями source_id, title, text, score)")
        async def knowledge_retriever(query: str, k: int = 5) -> str:
            logging.info(f"[Knowledge-Retriever] query={query!r} k={k}")
            chunks = await self.hybrid_retrieve_chunks(query, top_k=int(k))

            # Вернём JSON-строку + человеко-читаемую секцию (модель/инструмент предпочитает текст)
            return json.dumps({"ok": True, "sources": chunks}, ensure_ascii=False)
        tools.append(knowledge_retriever)

        RAG = f"""\n{RAG_SHOP}\n"""
        RAG = """
            Если тебе нужно предоставить фактическую информацию, документы или цитаты из знаний агента - сначала вызови инструмент `Knowledge-Retriever(query, k)` с коротким запросом.
            - Используй только те фрагменты, которые вернул инструмент.
            - При каждой конкретной фактической ссылке добавляй [source_id: <id>] прямо в текст ответа.
            - Если релевантность результатов низкая (score плохой) - честно скажи, что данных недостаточно.
        """
        AGENT_NAME = cfg.get('agent_name')
        AGENT_ROLE = cfg.get('agent_role')

        logging.info(f"\n=== [agents_setup] {AGENT_NAME}: {self.agent_id} ===\n")
        
        AGENT_INSTR = await agent_instruction(business_id, self.agent_id, cfg)

        # Генератор  AI-агента
        if AGENT_ROLE == "AI-консультант":
            self.AIconsultant = Agent(
                name = f"AI-консультант {AGENT_NAME}",
                instructions = AGENT_INSTR + RAG,
                model = "gpt-4o-mini",
                tools = tools,
                mcp_servers = [self.mcp_memory],
            )
            
        elif AGENT_ROLE == "AI-продавец":
            self.AIconsultant = Agent(
                name = f"AI-продавец {AGENT_NAME}",
                instructions = AGENT_INSTR + RAG,
                model = "gpt-4o-mini",
                tools = tools,
                mcp_servers = [self.mcp_memory],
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
                mcp_servers = [self.mcp_memory],
            )
        # logging.info(f"[agents_setup] Подключённые инструменты: {[tool.name for tool in tools]}")

        # тестовый вызов, только для отладки
        # logging.info("[agents_setup] Тестовый запуск hybrid_retrieve …")
        try:
            test_res = await self.hybrid_retrieve("тестовый запрос", top_k=3)
            # logging.info(f"[agents_setup] Результат тестового вызова hybrid_retrieve: {test_res!r}")
        except Exception:
            logging.exception("[agents_setup] Тестовый вызов hybrid_retrieve упал")

        return self.AIconsultant


    async def invoke_for_user(self, 
        user_message: str, 
        business_id: str | UUID,
        business_name: str,
        agent_id: str | UUID, 
        thread_id: str | UUID,
        customer_id: str, 
        attachments: Optional[List[str]] = None, 
        files_meta: Optional[List[str]] = None
    ) -> str:
        """Вызов AI-агента 
        для общения с пользователем
        """
        if not self._initialized:
            self.AIconsultant = await self.agents_setup()
            self._initialized = True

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
                    # Распарсим JSON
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
    







    # async def hybrid_retrieve(self, query: str, top_k: int = 5) -> str:
    #     logging.info(f"[hybrid_retrieve] Запрос в векторную БД: «{query}», top_k={top_k}")

    #     # Эмбеддинг запроса (dense)
    #     resp = await self.openai_client.embeddings.create(model="text-embedding-3-small", input=query)
    #     dense_vec = resp.data[0].embedding
        
    #     # Генерация sparse-вектора (через FastEmbed)
    #     loop = asyncio.get_running_loop()
    #     sparse_vec = None
    #     logging.info(f"[hybrid_retrieve] fastembed methods: {dir(self.sparse_embedder)}")

    #     try:
    #         # Асинхронный метод aembed_query
    #         if hasattr(self.sparse_embedder, "aembed_query"):
    #             sparse_vec = await self.sparse_embedder.aembed_query(query)

    #         # Асинхронный метод embed_query
    #         elif hasattr(self.sparse_embedder, "embed_query") and asyncio.iscoroutinefunction(self.sparse_embedder.embed_query):
    #             sparse_vec = await self.sparse_embedder.embed_query(query)

    #         # Синхронный embed_query - запускаем в executor
    #         elif hasattr(self.sparse_embedder, "embed_query"):
    #             sparse_vec = await loop.run_in_executor(None, self.sparse_embedder.embed_query, query)

    #         # Fallback: метод embed (часто встречается)
    #         elif hasattr(self.sparse_embedder, "embed"):
    #             if asyncio.iscoroutinefunction(self.sparse_embedder.embed):
    #                 sparse_vec = await self.sparse_embedder.embed(query)
    #             else:
    #                 sparse_vec = await loop.run_in_executor(None, self.sparse_embedder.embed, query)
    #         else:
    #             logging.warning("[hybrid_retrieve] fastembed: не найден метод embed_query/embed, пропускаю sparse")
    #             sparse_vec = None
    #     except Exception:
    #         logging.exception("[agent.py] sparse embed error")
    #         sparse_vec = None

    #     # Фильтр по agent_id
    #     user_filter = q_models.Filter(
    #         must=[q_models.FieldCondition(
    #                 key="agent_id", match=q_models.MatchValue(value=str(self.agent_id))
    #         )]
    #     )
    #     # logging.info(f"[hybrid_retrieve] dense_vec длина={len(dense_vec)}, "
    #         # f"sparse_vec={'есть' if sparse_vec else 'нет'}")

    #     sparse_vec = None  
    #     logging.info(f"[hybrid_retrieve] dense_vec длина={len(dense_vec)}, sparse_vec отключён (forced None)")
    #     try:
    #         # Запрос hybrid search в Qdrant
    #         if sparse_vec:
    #             logging.info("[hybrid_retrieve] Используем гибридный поиск (sparse + dense)")
    #             result = await self.qdrant.query_points(
    #                 collection_name=self.collection,
    #                 prefetch=[
    #                     q_models.Prefetch(query=sparse_vec, using="sparse", limit=top_k*2),
    #                     q_models.Prefetch(query=dense_vec, using="dense", limit=top_k*2),
    #                 ],
    #                 query=q_models.FusionQuery(fusion=q_models.Fusion.RRF),
    #                 query_filter=user_filter,
    #                 limit=top_k,
    #                 with_payload=["text"]
    #             )
    #         else:
    #             logging.info("[hybrid_retrieve] Используем только dense-поиск")
    #             result = await self.qdrant.search(
    #                 collection_name=self.collection,
    #                 query_vector=dense_vec,
    #                 limit=top_k,
    #                 query_filter=user_filter,
    #                 with_payload=["text"]
    #             )
    #         logging.info(f"[hybrid_retrieve] Получено документов: {len(result)}")
    #     except Exception as e:
    #         logging.error(f"[agent.py] hybrid search error: {e}")
    #         return ""

    #     # Собираем payload’ы в единый блок
    #     texts = [p.payload.get("text", "") for p in result]
    #     logging.info(f"[agent.py] hybrid_retrieve | texts:\n\n\n{texts}")
        
    #     return "\n\n".join(texts)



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