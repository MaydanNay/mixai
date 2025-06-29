from qdrant_client import QdrantClient

client = QdrantClient(url="http://localhost:6333")

# 1) Здоровье
print("Health:", client.health())

# 2) Список коллекций
collections = client.get_collections()
print("Collections:", [c.name for c in collections.collections])

# 3) Информация по конкретной коллекции
if collections.collections:
    name = collections.collections[0].name
    info = client.get_collection(name)
    print(f"Collection '{name}' info:", info)
