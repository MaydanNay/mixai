import re
import os
import glob
import uuid
import asyncio
import logging
from typing import Union
from dotenv import load_dotenv
from openai import AsyncOpenAI
from fastembed import SparseTextEmbedding
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.models import VectorParams, PointStruct, SparseVectorParams

# Загрузка окружения
load_dotenv('src/config/.env.docker', override=True)

# Конфигурации
OPENAI_KEY = os.getenv("OPENAI_KEY")
QDRANT_URL = os.getenv("QDRANT_URL")
if not OPENAI_KEY or not QDRANT_URL:
    raise ValueError("OPENAI_KEY или QDRANT_URL не найден!")

# Инициализация клиентов
client = AsyncOpenAI(api_key=OPENAI_KEY)
qdrant = AsyncQdrantClient(url=QDRANT_URL)

sparse_embedder = SparseTextEmbedding(model_name="prithivida/Splade_PP_en_v1")

def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

async def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks, buf = [], []
    count = 0
    for sent in sentences:
        words = sent.split()
        if count + len(words) > chunk_size:
            chunks.append(" ".join(buf))
            buf, count = words.copy(), len(words)
        else:
            buf.extend(words)
            count += len(words)
    if buf:
        chunks.append(" ".join(buf))
    return chunks

async def embed_texts(texts: list[str]) -> list[list[float]]:
    resp = await client.embeddings.create(model="text-embedding-3-small", input=texts)
    return [d.embedding for d in resp.data]


# Загрузка данных в векторную БД
async def insert_qdrant(
    agent_id: str, 
    source: Union[str, list[dict[str, str]]], 
    collection_name: str, 
    chunk_min_words: int = 20
):
    logging.info(f"[ingest.py] source {source}")

    # Создаём коллекцию
    # qdrant.recreate_collection(
    #     collection_name=collection_name,
    #     vectors_config={"dense": VectorParams(size=1536, distance="Cosine")},
    #     sparse_vectors_config={"sparse": SparseVectorParams(index=models.SparseIndexParams(on_disk=False))}
    # )
    # await qdrant.recreate_collection(
    #     collection_name=collection_name,
    #     vectors_config=VectorParams(size=1536, distance="Cosine"),
    # )
    # Загружаем записи
    if isinstance(source, str):
        file_paths = glob.glob(source)
        records = []
        for fp in file_paths:
            doc_id = os.path.splitext(os.path.basename(fp))[0]
            raw = open(fp, encoding="utf-8").read()
            clean = clean_text(raw)   
            records.append({"id": doc_id, "text": clean})
    else:
        # Для структурированных данных применяем clean_text к каждому тексту
        records = [ {"id": rec["id"], "text": clean_text(rec["text"]) } for rec in source ]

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

    # Отфильтровываем слишком короткие чанки
    # filtered = [(m, t) for m, t in zip(all_meta, all_texts) if len(t.split()) >= chunk_min_words]
    # if not filtered:
    #    logging.info("[ingest.py] Нет чанков нужной длины, выходим")
    #    return
    # all_meta, all_texts = zip(*filtered)

    filtered = []
    for m, t in zip(all_meta, all_texts):
        if len(t.split()) >= chunk_min_words:
            filtered.append((m, t))
        else:
            # всё равно сохраняем короткие описания
            filtered.append((m, t))
    all_meta, all_texts = zip(*filtered)

    # Генерируем sparse эмбеддинги асинхронно
    loop = asyncio.get_running_loop()
    sparse_vectors = []
    for chunk in all_texts:
        try:
            vec = await loop.run_in_executor(None, sparse_embedder.embed_query, chunk)
            sparse_vectors.append(vec)
        except Exception as e:
            logging.error(f"[ingest.py] sparse embed error: {e}")
            sparse_vectors.append([])
                                         
    # Эмбеддим dense чанки
    embeddings = await embed_texts(list(all_texts))

    # Формируем PointStruct
    points: list[PointStruct] = []
    for meta, dense_vec, sparse_vec, text in zip(all_meta, embeddings, sparse_vectors, all_texts):
        points.append(PointStruct(
            id=str(uuid.uuid4()),
            # vector={"dense": dense_vec, "sparse": sparse_vec},
            vector=dense_vec,
            payload={
                "agent_id": agent_id,
                "doc_id": meta["orig_id"],
                "chunk_index": meta["chunk_index"],
                "source_type": collection_name,
                "text": text
            }
        ))

    # Заливка в Qdrant
    await qdrant.upsert(collection_name=collection_name, points=points)
    logging.info(f"Ingested {len(points)} chunks into Qdrant collection '{collection_name}'")
