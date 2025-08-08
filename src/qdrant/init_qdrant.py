import os
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams

client = QdrantClient(url=os.getenv("QDRANT_URL"), api_key=os.getenv("QDRANT_API_KEY"))
client.recreate_collection(
    collection_name="mixlink_shop",
    vectors_config=VectorParams(size=1536, distance="Cosine")
)
print("❇️ Коллекция mixlink_shop создана/пересоздана")
