# tests/test_qdrant_search.py
import os
import uuid
import asyncio
from datetime import datetime, timezone
from src.modules.qdrant.search_utils import search_and_fetch_db
from src.modules.qdrant.indexer import index_chunks_to_qdrant
from src.modules.base.repositories.knowledge_repo import KnowledgeRepo
from src.modules.base.utils.openai_client import OpenAIWrapper

# Импорты для создания/получения клиентов
from src.modules.qdrant.client import create_qdrant_client
from src.database.db_connection import db_conn

async def run_test():
    # при необходимости инициализируйте пул БД (если вы запускаете скрипт вне сервера)
    try:
        await db_conn.init_db_pool()   # если ваш db_conn имеет такую функцию
    except Exception:
        # возможно уже инициализирован в окружении приложения — игнорируем
        pass

    # создаём локальный qdrant client (async)
    qdrant_client = await create_qdrant_client()

    owner_id = str(uuid.uuid4())
    source_id = str(uuid.uuid4())
    title = "test doc for RAG"
    texts = [
        "Как повысить конверсию лендинга: улучшить заголовок и призыв к действию.",
        "A/B тестирование форм, минимизация полей, доверительные элементы — примеры.",
    ]

    openai_wrapper = OpenAIWrapper(api_key=os.getenv("OPENAI_KEY"))

    # 1) Получаем эмбеддинги
    emb_batch = await openai_wrapper.create_embeddings(texts)
    if not emb_batch or any(e is None for e in emb_batch):
        print("Ошибка: пустой embedding. Проверьте OPENAI_KEY и лимиты.")
        await qdrant_client.close()
        return

    # 2) Upsert в Qdrant
    collection = os.getenv("QDRANT_COLLECTION", "knowledge")
    await index_chunks_to_qdrant(
        qdrant = qdrant_client,
        collection = collection,
        owner_id = owner_id,
        source_id = source_id,
        source_type = "file",
        title = title,
        texts = texts,
        embeddings = emb_batch,
        upsert_batch = 128,
        repo = None,
    )
    print("Indexed to Qdrant:", source_id)

    # 3) Добавляем запись в БД
    repo = KnowledgeRepo(db_conn)
    now = datetime.now(timezone.utc)
    metadata = {
        "orig_filename": "test.txt",
        "safe_filename": "test.txt",
        "file_url": f"/knowledge/file/{source_id}",
    }
    await repo.insert(owner_id, source_id, "file", None, title, "ready", 100, metadata, now)
    print("Inserted DB record for:", source_id)

    # 4) Выполняем поиск и подтягиваем DB записи
    results = await search_and_fetch_db(
        qdrant = qdrant_client,
        openai_wrapper = openai_wrapper,
        db = db_conn,
        owner_id = owner_id,
        query = "улучшение конверсии лендинга",
        allowed_source_ids = None,
        topn = 5,
    )

    import json
    print("Search results:")
    print(json.dumps(results, ensure_ascii=False, indent=2))

    # закрываем qdrant-client
    await qdrant_client.close()

if __name__ == "__main__":
    asyncio.run(run_test())
