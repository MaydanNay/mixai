import os
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, SparseVectorParams

client = QdrantClient(
    url=os.getenv("QDRANT_URL"), 
    api_key=os.getenv("QDRANT_API_KEY")
)
client.recreate_collection(
    collection_name="mixlink_shop",
    vectors_config=VectorParams(size=1536, distance="Cosine")
)
print("❇️ Коллекция mixlink_shop создана/пересоздана")


client = QdrantClient(
    url=os.getenv("QDRANT_URL"), 
    api_key=os.getenv("QDRANT_API_KEY")
)
client.recreate_collection(
    collection_name="agent_knowledge",
    vectors_config=VectorParams(size=1536, distance="Cosine"),
    # если используешь sparse:
    # sparse_vectors_config=SparseVectorParams(index=models.SparseIndexParams(on_disk=False))
)
print("✅ Коллекция agent_knowledge создана/пересоздана")
