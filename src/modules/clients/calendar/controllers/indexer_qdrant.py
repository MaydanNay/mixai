# src/modules/clients/calendar/controllers/indexer_qdrant.py

import os
import logging
from fastapi import Request

from src.modules.qdrant.indexer import index_chunks_to_qdrant, delete_points_for_source
from src.modules.qdrant.client import get_qdrant_client_from_request, get_openai_wrapper_from_request


async def _index_task_to_qdrant(
    request: Request | None, 
    user_id: str, 
    task_id: str, 
    title: str, 
    description: str = "",
    qdrant = None,
    openai_wrapper = None,
):
    try:
        if qdrant is None and request is not None:
            qdrant = get_qdrant_client_from_request(request)
        if openai_wrapper is None and request is not None:
            openai_wrapper = get_openai_wrapper_from_request(request)
        if not qdrant or not openai_wrapper:
            logging.info("Qdrant or OpenAI wrapper missing. Skipping calendar indexing for %s", task_id)
            return {"ok": False, "reason": "missing_qdrant_or_openai"}
        
        collection = os.getenv("QDRANT_COLLECTION", "knowledge")
        
        # Формируем тексты и получаем эмбеддинги
        text = (title or "") + ("\n\n" + (description or "") if description else "")
        texts = [text]

        raw = None
        if hasattr(openai_wrapper, "embed_texts"):
            raw = await openai_wrapper.embed_texts(texts)
        elif hasattr(openai_wrapper, "embed") and callable(getattr(openai_wrapper, "embed")):
            raw = await openai_wrapper.embed(texts)
        else:
            fn = getattr(openai_wrapper, "embeddings", None) or getattr(openai_wrapper, "create_embeddings", None)
            if fn:
                raw = await fn(texts)

        # Нормализуем в List[List[float]]
        embeddings = None
        if isinstance(raw, dict) and raw.get("data"):
            embeddings = [d.get("embedding") for d in raw["data"]]
        elif isinstance(raw, list) and raw and isinstance(raw[0], dict) and raw[0].get("embedding"):
            embeddings = [d["embedding"] for d in raw]
        else:
            embeddings = raw
        if not embeddings or not isinstance(embeddings, list) or not embeddings[0]:
            logging.warning("Empty embeddings for task %s. Skipping qdrant upsert.", task_id)
            return {"ok": False, "reason": "empty_embeddings"}

        metadata = {}
        # если есть дата/время в контексте — пробросим
        # предполагаем, что caller может передать start_date/start_time (если нет — можно добавить)
        # Здесь добавим, если они есть в title/description parse или переданы явно
        metadata["calendar_start_date"] = None
        metadata["calendar_start_time"] = None

        # Индексируем в Qdrant
        await index_chunks_to_qdrant(
            qdrant = qdrant,
            collection = collection,
            owner_id = str(user_id),
            source_id = str(task_id),
            source_type = "calendar_task",
            title = title,
            texts = texts,
            embeddings = embeddings,
            metadata = metadata
        )

        return {"ok": True}
    except Exception:
        logging.exception("_index_task_to_qdrant failed for %s", task_id)
        return {"ok": False, "reason": "exception"}


async def _delete_task_from_qdrant(request: Request | None, user_id: str, task_id: str, qdrant = None):
    try:
        if qdrant is None and request is not None:
            qdrant = get_qdrant_client_from_request(request)
        if not qdrant:
            logging.info("No qdrant client in state. Skipping delete for %s", task_id)
            return {"ok": False, "reason": "no_qdrant"}
        
        collection = os.getenv("QDRANT_COLLECTION", "knowledge")

        # Удаляем из Qdrant
        await delete_points_for_source(
            qdrant = qdrant, 
            collection = collection, 
            owner_id = str(user_id), 
            source_id = str(task_id)
        )
        return {"ok": True}
    except Exception:
        logging.exception("_delete_task_from_qdrant failed for %s", task_id)
        return {"ok": False, "reason": "exception"}
