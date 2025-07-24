import os
import json
import httpx
import base64
import asyncio
import logging
from agents import Agent, Runner, Tool
from typing import Dict, List, Optional

from openai import AsyncOpenAI
from fastembed import SparseTextEmbedding
from qdrant_client import AsyncQdrantClient, models as q_models

from src.database.db_connection import db_conn
from src.modules.bots.foryouflowers.subagents import OpenAIAgents
from src.modules.bots.agent_instructions import get_business_product

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain", "input_image"]

    def __init__(self, 
        agent_id: str = None, access_token: str = None, customer_id: str = None, 
        crm: str = None, channel: str = None, customer_name: str = None
    ):
        super().__init__(access_token=access_token, agent_id=agent_id, customer_id=customer_id)
        self.crm = crm
        self.channel = channel
        self.customer_name = customer_name
        self._initialized = False
        
        openai_key = os.getenv("OPENAI_KEY")
        if not openai_key:
            raise ValueError("[agent.py] OPENAI_KEY не найден в .env файле!")
        self.openai_client = AsyncOpenAI(api_key=openai_key)

        self.qdrant = AsyncQdrantClient(
            url=os.getenv("QDRANT_URL"),
            api_key=os.getenv("QDRANT_API_KEY", None)
        )
        self.collection = "products_collection"
        self.sparse_embedder = SparseTextEmbedding(model_name="prithivida/Splade_PP_en_v1")

    

    async def hybrid_retrieve(self, query: str, top_k: int = 5) -> str:
        # Эмбеддинг запроса (dense)
        resp = await self.openai_client.embeddings.create(model="text-embedding-3-small", input=query)
        dense_vec = resp.data[0].embedding
        
        # Генерация sparse-вектора (через FastEmbed)
        loop = asyncio.get_running_loop()
        try:
            sparse_vec = await loop.run_in_executor(None, self.sparse_embedder.embed_query, query)
        except Exception as e:
            logging.error(f"[agent.py] sparse embed error: {e}")
            sparse_vec = None

        # Фильтр по agent_id
        user_filter = q_models.Filter(
            must=[q_models.FieldCondition(
                    key="agent_id", match=q_models.MatchValue(value=self.agent_id)
            )]
        )

        # Запрос hybrid search в Qdrant
        try:
            if sparse_vec:
                result = await self.qdrant.query_points(
                    collection_name=self.collection,
                    prefetch=[
                        q_models.Prefetch(query=sparse_vec, using="sparse", limit=top_k*2),
                        q_models.Prefetch(query=dense_vec, using="dense", limit=top_k*2),
                    ],
                    query=q_models.FusionQuery(fusion=q_models.Fusion.RRF),
                    filter=user_filter,
                    limit=top_k,
                    with_payload=["text"]
                )
            else:
                result = await self.qdrant.search(
                    collection_name=self.collection,
                    query_vector=dense_vec,
                    limit=top_k,
                    filter=user_filter,
                    with_payload=["text"]
                )
            logging.info(f"[agent.py] hybrid_retrieve | hits: {len(result)}")
        except Exception as e:
            logging.error(f"[agent.py] hybrid search error: {e}")
            return ""

        # Собираем payload’ы в единый блок
        texts = [p.payload.get("text", "") for p in result]
        logging.info(f"[agent.py] hybrid_retrieve | texts:\n\n\n{texts}")
        
        return "\n\n".join(texts)


    async def initialize(self):
        # Извлекаем данные агента из БД
        config = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs WHERE agent_id = $1
        """, params=(self.agent_id,),)
        if not config:
            logging.error(f"Агент с ID {self.agent_id} не найден в bots.agent_configs")
            raise ValueError(f"Агент с ID {self.agent_id} не найден")
        self.cfg = config[0]

        return self.cfg
    
    async def agents_setup(self):
        cfg = await self.initialize()
        agent_name = cfg['agent_name']
        agent_style = cfg['agent_style']

        # products_list = await get_business_product(self.agent_id)

        agent_inst = f"""
            **Твоя роль:**
                - Ты AI-консультант, тебя зовут {agent_name}
                - Придерживайся стилю общения: {agent_style}

            **Твоя задача:**
                - Анализировать запросы клиентов, определять язык (русский/казахский) и тему (продукция, заказ, общие вопросы).
                - Следить за контекстом беседы, избегая повторов.
                - Предлагать варианты на основе запросов клиента.
                - Анализировать изображения и использовать в контексте беседы.

            **RAG:**
                - Когда нужно дать клиенту дополнительные подробности, сначала вызывай инструмент RAG-Retriever с коротким запросом, а потом включай полученный текст в ответ.

            **Общие правила ответов:**
                1. Язык ответа:
                    - Отвечать на русском или казахском языке в зависимости от запроса.
                    - Если язык неясен, уточни у пользователя на каком языке продолжить диалог 
                        Пример:
                            assistant: «Подскажите пожалуйста, на каком языке продолжим диалог, на русском или на казахском?»
                            
                2. Отвечай кратко и чётко, не повторяя одно и то же.

                3. Поддерживать контекст диалога.

                4. Использу символ "|" для логического разделения предложений, с помощью "|" сообщения будут отправляться поочередно
                    Пример:
                        assistant: "1 сообщение | 2 сообщение"

                5. При неоднозначности уточнять:
                    Пример:
                        assistant: «Извините, не совсем понял. Можете уточнить?»

                6. В случае запроса вне тематики магазина: мягко перенаправлять к выбору цветов.
                    Пример:
                        user: "Что такое зима?"
                        assistant: "Зима — время для уютных букетов, которые согреют вашу душу! ❄️🌸 Хотите букет для зимнего настроения?"

                7. Для сложных вопросов (жалобы, возвраты, работа) выдавать контакты менеджера:
                    Пример:
                        assistant: «Понимаю, лучше обсудить это с менеджером. Свяжитесь по WhatsApp [ссылка на Whatsapp] 😊»

            **Данные бизнеса**
                {cfg['agent_business_data']}

            **Воронка и скрипты продаж:**
                {cfg['agent_scripts']}
        """

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name = f"AI-консультант {agent_name}",
            instructions = agent_inst,
            model = "gpt-4o-mini",
            mcp_servers = [self.mcp_memory],
        )
        
        async def rag_retriever(query: str) -> str:
            # Runner.run возвращает объект с полем `final_output`
            result = await Runner.run(self.hybrid_retrieve, query)
            return result.final_output

        rag_tool = Tool(
            name="RAG-Retriever",
            description="Гибридный поиск по базе (dense + sparse)",
            func=rag_retriever
        )
        self.AIconsultant.tools = getattr(self.AIconsultant, "tools", []) + [rag_tool]

        return self.AIconsultant


    
    async def invoke_for_user(self, 
        user_message: str, agent_id: str, customer_id: str, attachments: Optional[List[str]] = None
    ) -> str:
        """Вызов агента AI-консультанта для общения с пользователем
        """
        if not self._initialized:
            self.AIconsultant = await self.agents_setup()
            self._initialized = True

        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"agent_id": agent_id, "customer_id": customer_id}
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
                # Прошлые сообщения клиента из истории диалога
                if rec.get("customer_message"):
                    msg = json.loads(rec["customer_message"])
                    text = msg.get("content")
                    if text:
                        input_messages.append({"role": "user", "content": text})
                    for att in msg.get("attachments", []):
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
                    msg = json.loads(val)
                    text = msg.get("content")
                    if text:
                        input_messages.append({"role": "assistant", "content": text})

        # Текущие изображения
        if attachments:
            imgs = []
            async with httpx.AsyncClient() as client:
                for url in attachments:
                    try:
                        resp = await client.get(url)
                        resp.raise_for_status()
                        b64 = base64.b64encode(resp.content).decode("ascii")
                        data_uri = f"data:image/jpeg;base64,{b64}"
                        imgs.append({"type": "input_image", "image_url": data_uri})
                    except Exception as e:
                        logging.error(f"Не удалось получить или закодировать {url}: {e}")
            if imgs:
                input_messages.append({"role": "user", "content": imgs})

        # Текущее сообщение
        if user_message and user_message.strip():
            input_messages.append({"role": "user", "content": user_message})

        # Обрезаем историю диалога
        if len(input_messages) > 300:
            input_messages = input_messages[-300:]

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