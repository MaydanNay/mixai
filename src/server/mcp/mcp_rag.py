# src/server/mcp/mcp_rag.py

import json
import logging
from mcp import Tool
from mcp.types import TextContent
from agents.mcp.server import MCPServer, CallToolResult

from src.database.db_connection import db_conn
from src.modules.qdrant.search_utils import search_and_fetch_db
from src.modules.qdrant.client import get_qdrant_client_from_request, get_openai_wrapper_from_request

logger = logging.getLogger("mcp.rag")

class RAGServer(MCPServer):
    def __init__(self):
        self._name = "RAGServer"
        self.qdrant = None
        self.openai_wrapper = None

    @property
    def name(self):
        return self._name

    async def connect(self):
        pass

    async def cleanup(self):
        pass

    async def list_tools(self,  run_context=None, agent=None, **kwargs):
        return [
            Tool(
                name = "Knowledge-Retriever",
                description = "Возвращает JSON: {ok, sources: [{source_id, title, text, score, offset}], text}",
                inputSchema = {"type": "object", "properties": {"business_id": {"type": "string"}, "query": {"type": "string"}, "k": {"type": "integer"}}, "required": ["business_id", "query"]}
            )
        ]

    async def list_prompts(self) -> list:
        return []

    async def get_prompt(self, prompt_id: str):
        return None
    
    async def _ensure_clients(self):
        if self.qdrant is None:
            try:
                self.qdrant = get_qdrant_client_from_request()
            except Exception:
                self.qdrant = None
        if self.openai_wrapper is None:
            try:
                self.openai_wrapper = get_openai_wrapper_from_request()
            except Exception:
                self.openai_wrapper = None


    async def call_tool(self, tool_name: str, parameters: dict):
        if tool_name != "Knowledge-Retriever":
            return CallToolResult(content=[TextContent(type="text", text=f"Unknown tool {tool_name}")], isError=True)

        business_id = parameters.get("business_id")
        query = parameters.get("query")
        k = int(parameters.get("k") or 5)
        selected_ids = parameters.get("selected_ids")

        # Normalize selected_ids to list[str] or None
        allowed = None
        if selected_ids:
            if isinstance(selected_ids, (list, tuple)):
                allowed = [str(x) for x in selected_ids]
            else:
                try:
                    allowed = json.loads(selected_ids)
                    if not isinstance(allowed, (list, tuple)):
                        allowed = [str(allowed)]
                except Exception:
                    allowed = [s.strip() for s in str(selected_ids).split(",") if s.strip()]
        if not business_id or not query:
            return CallToolResult(content=[TextContent(type="text", text=json.dumps({"ok": False, "error": "missing_params"}))], isError=True)

        # Убедимся, что клиенты есть
        await self._ensure_clients()
        logger.debug("RAGServer clients: qdrant=%r (%s) openai_wrapper=%r (%s)",
            self.qdrant, type(self.qdrant).__name__ if self.qdrant else None,
            self.openai_wrapper, type(self.openai_wrapper).__name__ if self.openai_wrapper else None
        )
        
        logger.info("RAGServer params: business_id=%s k=%s allowed=%s", business_id, k, allowed)

        if not self.qdrant or not self.openai_wrapper:
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"ok": False, "error": "missing_clients"}))],
                isError=True
            )

        try:
            raw_hits = await search_and_fetch_db(
                qdrant = self.qdrant,
                openai_wrapper = self.openai_wrapper,
                db = db_conn,
                owner_id = str(business_id),
                query = query,
                allowed_source_ids = allowed,
                topn = k
            )

            # Привести к ожидаемому формату: {source_id, title, text, score, payload, db}
            chunks = []
            for h in raw_hits:
                payload = h.get("payload") or {}
                dbrec = h.get("db") or {}
                text_preview = h.get("text_preview") or payload.get("text_preview") or ""
                source_id = payload.get("source_id") or h.get("id")
                title = ""
                if isinstance(dbrec, dict):
                    title = dbrec.get("title") or payload.get("title") or ""
                chunks.append({
                    "source_id": source_id,
                    "title": title,
                    "text": text_preview,
                    "score": float(h.get("score")) if h.get("score") is not None else None,
                    "payload": payload,
                    "db": dbrec
                })

            joined = "\n\n".join([f"{c.get('text','')}\n[source_id: {c.get('source_id')}] " for c in chunks])
            payload = {"ok": True, "sources": chunks, "text": joined}
            return CallToolResult(content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))])
        except Exception:
            logger.exception("RAGServer search failed (search_and_fetch_db)")
            return CallToolResult(content=[TextContent(type="text", text=json.dumps({"ok": False, "error": "search_failed"}))], isError=True)