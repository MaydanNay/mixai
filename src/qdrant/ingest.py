import os
import glob
import json
import uuid
import logging
from typing import Union
from openai import AsyncOpenAI
from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, PointStruct

# Загрузка окружения
load_dotenv('src/config/.env.docker', override=True)

# Конфиг
OPENAI_KEY = os.getenv("OPENAI_KEY")
if not OPENAI_KEY:
    raise ValueError("[ingest.py] OPENAI_KEY не найден в .env файле!")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "documents")
COLLECTION_NAME = "test"

# Инициализация клиентов
client = AsyncOpenAI(api_key=OPENAI_KEY)
qdrant = QdrantClient(url=QDRANT_URL)

# Создаём коллекцию
qdrant.recreate_collection(
    collection_name=COLLECTION_NAME,
    vectors_config=VectorParams(size=1536, distance="Cosine")
)

async def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        start += chunk_size - overlap
    return chunks

async def embed_texts(texts: list[str]) -> list[list[float]]:
    resp = await client.embeddings.create(model="text-embedding-3-small", input=texts)
    return [d.embedding for d in resp.data]


# Загрузка данных в векторную БД
async def insert_qdrant(source: Union[str, list[dict[str, str]]]):
    logging.info(f"[ingest.py] source {source}")

    if isinstance(source, str):
        file_paths = glob.glob(source)
        records = []
        for fp in file_paths:
            doc_id = os.path.splitext(os.path.basename(fp))[0]
            text = open(fp, encoding="utf-8").read()
            records.append({"id": doc_id, "text": text})
    else:
        records = source

    # Разбиваем на чанки
    all_texts = []
    all_meta = []
    for rec in records:
        chunks = await chunk_text(rec["text"])
        for idx, chunk in enumerate(chunks):
            all_texts.append(chunk)
            all_meta.append({
                "orig_id": rec["id"],
                "chunk_index": idx
            })
    if not all_texts:
        logging.info("No texts to embed")
        return

    # Эмбеддим все чанки
    embeddings = await embed_texts(all_texts)

    # Формируем PointStruct
    points: list[PointStruct] = []
    for meta, emb, text in zip(all_meta, embeddings, all_texts):
        point_id = str(uuid.uuid4())
        points.append(PointStruct(
            id=point_id,
            vector=emb,
            payload={
                "doc_id": meta["orig_id"],
                "chunk_index": meta["chunk_index"],
                "text": text
            }
        ))

    # Заливка в Qdrant
    qdrant.upsert(collection_name=COLLECTION_NAME, points=points)
    logging.info(f"Ingested {len(points)} chunks into Qdrant collection 'test'")
