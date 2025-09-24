import asyncio
from qdrant_client import AsyncQdrantClient
import os

async def inspect():
    qc = AsyncQdrantClient(url=os.getenv("QDRANT_URL"), api_key=os.getenv("QDRANT_API_KEY") or None)
    collection = os.getenv("QDRANT_COLLECTION", "knowledge")
    # Получим пару точек
    pts = await qc.scroll(collection_name=collection, limit=5, with_vector=True)
    for p in pts:
        print("id:", p.id)
        # payload fields
        print("payload keys:", list(p.payload.keys()) if p.payload else None)
        # vectors (зависит от версии клиента, но обычно p.vector or p.vectors)
        print("vector (raw):", getattr(p, "vector", None))
        # Если есть named vectors:
        try:
            print("vectors_named:", p.vectors)
        except Exception:
            pass
    await qc.close()

asyncio.run(inspect())
