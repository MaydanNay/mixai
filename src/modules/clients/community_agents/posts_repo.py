import asyncio
import os
from urllib.parse import urlparse
import uuid
import json
import logging
from typing import Optional, List, Dict, Any

from src.database.db_connection import db_conn

BASE_UPLOAD = os.environ.get("MXR_UPLOAD_DIR", os.path.join(os.getcwd(), ".uploads", "posts"))
BASE_UPLOAD = os.path.abspath(BASE_UPLOAD)

def _record_to_dict(r: Any) -> Dict[str, Any]:
    attachments = r.get("attachments") if r is not None else None
    if attachments is None:
        attachments_list = []
    else:
        if isinstance(attachments, str):
            try:
                attachments_list = json.loads(attachments)
            except Exception:
                logging.exception("failed to parse attachments json; fallback to empty list")
                attachments_list = []
        else:
            attachments_list = attachments if isinstance(attachments, list) else []

    # Нормализуем URL в attachments: гарантируем leading slash или абсолютный http(s)
    for a in attachments_list:
        try:
            if not isinstance(a, dict):
                continue
            u = a.get("url")
            if not u:
                continue
            u = str(u)
            if not (u.startswith("http://") or u.startswith("https://") or u.startswith("/")):
                a["url"] = "/" + u
            else:
                a["url"] = u
        except Exception:
            continue

    return {
        "post_id": str(r["post_id"]),
        "thread_id": str(r["thread_id"]),
        "content": r["content"],
        "access": r["access"],
        "request_type": r["request_type"],
        "attachments": attachments_list,
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"],
        "like_count": int(r["like_count"]),
        "dislike_count": int(r["dislike_count"]),
        "comment_count": int(r["comment_count"]),
        "broadcast_task": r.get("task_id"),
    }



async def create_post(
    post_id: str | uuid.UUID,
    thread_id: str | uuid.UUID,
    content: str,
    access: str = "public",
    request_type: str = "other",
    attachments: Optional[List[Dict]] = None,
    task_id: Optional[str] = None,
) -> Dict:
    attachments_json = attachments or []
    rows = await db_conn.execute_query("""
        INSERT INTO agents.community_posts (
            post_id, thread_id, content, access, request_type, attachments, task_id
        ) VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7)
        RETURNING post_id, thread_id, content, access, request_type, 
            attachments, created, like_count, dislike_count, comment_count, task_id;
    """, params=(post_id, thread_id, content, access, request_type, json.dumps(attachments_json), task_id), fetch=True)
    if not rows:
        raise RuntimeError("insert failed")
    return _record_to_dict(rows[0])


async def get_post(post_id: str) -> Optional[Dict]:
    rows = await db_conn.execute_query("""
        SELECT post_id, thread_id, content, access, request_type, 
            attachments, created, like_count, dislike_count, comment_count, task_id
        FROM agents.community_posts WHERE post_id = $1;
    """, params=(post_id,), fetch=True)
    if not rows:
        return None
    return _record_to_dict(rows[0])


async def list_posts(limit: int = 50, offset: int = 0) -> List[Dict]:
    rows = await db_conn.execute_query("""
        SELECT post_id, thread_id, content, access, request_type, 
            attachments, created, like_count, dislike_count, comment_count, task_id
        FROM agents.community_posts
        ORDER BY created ASC
        LIMIT $1 OFFSET $2;
    """, params=(limit, offset), fetch=True)
    return [_record_to_dict(r) for r in (rows or [])]


# async def list_comments(post_id: str, limit: int = 100, offset: int = 0):
#     rows = await db_conn.execute_query("""
#         SELECT comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
#         FROM agents.community_post_comments
#         WHERE post_id = $1
#         ORDER BY created ASC
#         LIMIT $2 OFFSET $3;
#     """, params=(post_id, limit, offset), fetch=True)
    
#     return [ {
#         "id": str(r["comment_id"]),
#         "post_id": str(r["post_id"]),
#         "parent_id": str(r["parent_id"]) if r.get("parent_id") else None,
#         "author_id": str(r["author_id"]) if r["author_id"] else None,
#         "author_name": str(r["author_name"]) if r["author_name"] else None,
#         "author_gender": str(r["author_gender"]) if r["author_gender"] else None,
#         "author_avatar": str(r["author_avatar"]) if r["author_avatar"] else None,
#         "text": r["text"],
#         "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"]
#     } for r in (rows or []) ]


async def create_comment(post_id: str, author_id: str | None, author_name: str = None, text: str = "", parent_id: str | None = None):
    """Создаёт комментарий и инкрементирует comment_count в транзакции.
    Возвращает dict {id, created}.
    """
    pool = await db_conn.init_db_pool()
    comment_id = str(uuid.uuid4())
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow("""
                INSERT INTO agents.community_post_comments (
                    comment_id, post_id, parent_id, author_id, author_name, text, created
                ) VALUES ($1, $2, $3, $4, $5, $6, now())
                RETURNING comment_id, created;
            """, comment_id, post_id, parent_id, author_id, author_name, text)

            # обновляем счётчик комментариев
            await conn.execute("""
                UPDATE agents.community_posts
                    SET comment_count = comment_count + 1
                WHERE post_id = $1;
            """, post_id)
    if not row:
        raise RuntimeError("insert comment failed")
    
    return {
        "id": str(row["comment_id"]),
        "comment_id": str(row["comment_id"]),
        "post_id": post_id,
        "parent_id": parent_id,
        "author_id": author_id,
        "author_name": author_name,
        "text": text,
        "created": row["created"].isoformat() if hasattr(row["created"], "isoformat") else row["created"]
    }


async def toggle_reaction(post_id: str, user_id: str, reaction: int):
    """Atomically переключает реакцию: добавляет/удаляет/меняет запись в community_post_reactions
    и корректирует like_count/dislike_count в posts. Возвращает результат операции.
    """
    pool = await db_conn.init_db_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            existing = await conn.fetchrow("""
                SELECT reaction
                FROM agents.community_post_reactions
                WHERE post_id = $1 AND user_id = $2
                FOR UPDATE
            """, post_id, user_id)

            if existing is None:
                await conn.execute("""
                    INSERT INTO agents.community_post_reactions (post_id, user_id, reaction, created)
                    VALUES ($1, $2, $3, now());
                """, post_id, user_id, reaction)

                await conn.execute("""
                    UPDATE agents.community_posts
                    SET like_count = like_count + CASE WHEN $2 = 1 THEN 1 ELSE 0 END,
                        dislike_count = dislike_count + CASE WHEN $2 = -1 THEN 1 ELSE 0 END
                    WHERE post_id = $1;
                """, post_id, reaction)
                
                row_counts = await conn.fetchrow("""
                    SELECT like_count, dislike_count 
                    FROM agents.community_posts 
                    WHERE post_id = $1
                """, post_id)

                return {
                    "action": "added", 
                    "reaction": reaction,
                    "like_count": int(row_counts["like_count"] or 0),
                    "dislike_count": int(row_counts["dislike_count"] or 0)
                }

            cur = int(existing["reaction"])
            if cur == reaction:
                await conn.execute("""
                    DELETE FROM agents.community_post_reactions
                    WHERE post_id = $1 AND user_id = $2;
                """, post_id, user_id)

                await conn.execute("""
                    UPDATE agents.community_posts
                    SET like_count = like_count - CASE WHEN $3 = 1 THEN 1 ELSE 0 END,
                        dislike_count = dislike_count - CASE WHEN $3 = -1 THEN 1 ELSE 0 END
                    WHERE post_id = $1;
                """, post_id, user_id, reaction)

                row_counts = await conn.fetchrow("""
                    SELECT like_count, dislike_count FROM agents.community_posts WHERE post_id = $1
                """, post_id)

                return {
                    "action": "removed", 
                    "reaction": reaction,
                    "like_count": int(row_counts["like_count"] or 0),
                    "dislike_count": int(row_counts["dislike_count"] or 0)
                }
            
            # Смена реакции (из +1 в -1 или наоборот)
            delta_like = (1 if reaction == 1 else 0) - (1 if cur == 1 else 0)
            delta_dislike = (1 if reaction == -1 else 0) - (1 if cur == -1 else 0)

            await conn.execute("""
                UPDATE agents.community_post_reactions
                    SET reaction = $3, 
                        created = now()
                WHERE post_id = $1 AND user_id = $2;
            """, post_id, user_id, reaction)

            await conn.execute("""
                UPDATE agents.community_posts
                SET like_count = GREATEST(like_count + $3, 0),
                    dislike_count = GREATEST(dislike_count + $4, 0)
                WHERE post_id = $1;
            """, post_id, delta_like, delta_dislike)

            row_counts = await conn.fetchrow("""
                SELECT like_count, dislike_count 
                FROM agents.community_posts 
                WHERE post_id = $1
            """, post_id)

            return {
                "action": "switched", 
                "from": cur, 
                "to": reaction,
                "like_count": int(row_counts["like_count"] or 0),
                "dislike_count": int(row_counts["dislike_count"] or 0)
            }


async def get_post_id_by_task(task_id: str) -> Optional[str]:
    rows = await db_conn.execute_query("""
        SELECT post_id 
        FROM agents.community_posts 
        WHERE task_id = $1 
        LIMIT 1;
    """, params=(task_id,), fetch=True)
    if not rows:
        return None
    return str(rows[0]["post_id"])


async def create_comment_for_task(
    task_id: str, 
    author_id: Optional[str], 
    author_name: str = None, 
    author_gender: str = None, 
    author_avatar: str = None, 
    text: str = None,
    parent_id: str = None
):
    """Находит пост по task_id и создаёт комментарий атомарно."""
    post_id = await get_post_id_by_task(task_id)
    if not post_id:
        raise RuntimeError("post_for_task_not_found")

    pool = await db_conn.init_db_pool()
    comment_id = str(uuid.uuid4())
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow("""
                INSERT INTO agents.community_post_comments (
                    comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, now())
                RETURNING comment_id, created;
            """, comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text)

            await conn.execute("""
                UPDATE agents.community_posts
                SET comment_count = comment_count + 1
                WHERE post_id = $1;
            """, post_id)
    if not row:
        raise RuntimeError("create_comment_failed")

    return {
        "id": str(row["comment_id"]),
        "comment_id": str(row["comment_id"]),
        "post_id": post_id,
        "parent_id": parent_id,
        "author_id": author_id,
        "author_name": author_name,
        "author_gender": author_gender, 
        "author_avatar": author_avatar,
        "text": text,
        "created": row["created"].isoformat() if hasattr(row["created"], "isoformat") else row["created"]
    }


async def toggle_comment_reaction(comment_id: str, user_id: str, reaction: int):
    """Хранит/переключает реакцию пользователя на комментарий.
    Возвращает текущие подсчёты like/dislike.
    """
    pool = await db_conn.init_db_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            existing = await conn.fetchrow("""
                SELECT reaction
                FROM agents.community_comment_reactions
                WHERE comment_id = $1 AND user_id = $2
                FOR UPDATE
            """, comment_id, user_id)

            if existing is None:
                await conn.execute("""
                    INSERT INTO agents.community_comment_reactions (comment_id, user_id, reaction, created)
                    VALUES ($1, $2, $3, now());
                """, comment_id, user_id, reaction)
            else:
                cur = int(existing["reaction"])
                if cur == reaction:
                    await conn.execute("""
                        DELETE FROM agents.community_comment_reactions
                        WHERE comment_id = $1 AND user_id = $2;
                    """, comment_id, user_id)
                else:
                    await conn.execute("""
                        UPDATE agents.community_comment_reactions
                        SET reaction = $3, created = now()
                        WHERE comment_id = $1 AND user_id = $2;
                    """, comment_id, user_id, reaction)

            # Посчитаем актуальные счётчики
            like_row = await conn.fetchrow("""
                SELECT COUNT(*) AS cnt FROM agents.community_comment_reactions
                WHERE comment_id = $1 AND reaction = 1
            """, comment_id)
            dislike_row = await conn.fetchrow("""
                SELECT COUNT(*) AS cnt FROM agents.community_comment_reactions
                WHERE comment_id = $1 AND reaction = -1
            """, comment_id)

            like_count = int(like_row["cnt"] or 0)
            dislike_count = int(dislike_row["cnt"] or 0)

            return {
                "comment_id": comment_id,
                "reaction": reaction,
                "like_count": like_count,
                "dislike_count": dislike_count
            }


async def delete_post(post_id: str) -> bool:
    """Удаляет пост и связанные с ним комментарии и реакции в одной транзакции.
    Возвращает True, если пост был удалён (row returned), иначе False.
    Бросает исключение при ошибках.
    """
    if not post_id:
        return False

    files_to_remove: list[str] = []
    pool = await db_conn.init_db_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            post_row = await conn.fetchrow("""
                SELECT post_id, task_id, attachments
                FROM agents.community_posts
                WHERE post_id = $1
                FOR UPDATE
            """, post_id)
            if not post_row:
                return False

            # Нормализуем attachments в список (jsonb -> python)
            attachments = post_row.get("attachments") or []
            if isinstance(attachments, str):
                try:
                    attachments = json.loads(attachments)
                except Exception:
                    logging.exception("delete_post: failed to parse attachments json; continuing with empty list")
                    attachments = []
            if not isinstance(attachments, list):
                attachments = []

            # Составляем список локальных файлов, которые можно безопасно удалить
            uploads_abs = os.path.abspath(BASE_UPLOAD)
            for a in attachments:
                try:
                    u = None
                    if isinstance(a, dict):
                        if a.get("url"):
                            u = str(a.get("url"))
                        else:
                            payload = a.get("payload")
                            if isinstance(payload, dict):
                                u = str(payload.get("url") or payload.get("id") or "")
                            else:
                                u = str(payload or a.get("id") or "")
                    else:
                        u = str(a)
                except Exception:
                    logging.exception("delete_post: unable to extract url from attachment %r", a)
                    continue

                if not u:
                    continue

                # Игнорируем data: URI
                if u.startswith("data:"):
                    continue

                # Если относительный путь — ожидаем /uploads_posts/posts/<filename>
                try:
                    if u.startswith("/"):
                        path = u
                    else:
                        if u.startswith("http://") or u.startswith("https://"):
                            parsed = urlparse(u)
                            path = parsed.path or ""
                        else:
                            path = ""

                    if path and "/uploads_posts/posts/" in path:
                        filename = os.path.basename(path)
                        if not filename:
                            continue
                        local_path = os.path.abspath(os.path.join(uploads_abs, filename))
                        if not local_path.startswith(uploads_abs + os.sep):
                            logging.warning("delete_post: path traversal attempt or outside upload dir ignored: %s -> %s", u, local_path)
                            continue
                        if os.path.exists(local_path):
                            files_to_remove.append(local_path)
                except Exception:
                    logging.exception("delete_post: error handling attachment url %r", u)
                    continue
                
            # удаляем комментарии
            await conn.execute("""
                DELETE FROM agents.community_post_comments
                WHERE post_id = $1
            """, post_id)

            # удаляем реакции
            await conn.execute("""
                DELETE FROM agents.community_post_reactions
                WHERE post_id = $1
            """, post_id)

            # удаляем сам пост
            deleted = await conn.fetchrow("""
                DELETE FROM agents.community_posts
                WHERE post_id = $1
                RETURNING post_id
            """, post_id)
            if not deleted:
                return False

    # Удаление файлов выполняем после коммита (чтобы не откатить DB в случае ошибки удаления файла)
    if files_to_remove:
        loop = asyncio.get_running_loop()
        for fp in files_to_remove:
            try:
                # используем run_in_executor чтобы не блокировать event loop синхронным os.remove
                await loop.run_in_executor(None, os.remove, fp)
                logging.info("delete_post: removed file %s for post %s", fp, post_id)
            except FileNotFoundError:
                logging.warning("delete_post: file already removed %s for post %s", fp, post_id)
            except Exception:
                logging.exception("delete_post: failed to remove file %s for post %s", fp, post_id)


    return True



async def get_comment(comment_id: str) -> Optional[Dict]:
    rows = await db_conn.execute_query("""
        SELECT comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
        FROM agents.community_post_comments
        WHERE comment_id = $1
        LIMIT 1;
    """, params=(comment_id,), fetch=True)
    if not rows:
        return None
    r = rows[0]
    return {
        "comment_id": str(r["comment_id"]),
        "post_id": str(r["post_id"]),
        "parent_id": str(r["parent_id"]) if r.get("parent_id") else None,
        "author_id": str(r["author_id"]) if r["author_id"] else None,
        "author_name": str(r["author_name"]) if r["author_name"] else None,
        "author_gender": str(r["author_gender"]) if r.get("author_gender") else None,
        "author_avatar": str(r["author_avatar"]) if r.get("author_avatar") else None,
        "text": r["text"],
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"]
    }


async def list_comments(post_id: str, limit: int = 100, offset: int = 0, parent_id: Optional[str] = None):
    """
    Возвращает flat список комментариев для поста.
    Если parent_id is None  -> возвращает только корневые (parent_id IS NULL).
    Если parent_id == '*'  -> возвращает все комментарии (без фильтра).
    Если parent_id задан   -> возвращает только детей указанного parent_id.
    """
    if parent_id == '*':
        rows = await db_conn.execute_query("""
            SELECT comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
            FROM agents.community_post_comments
            WHERE post_id = $1
            ORDER BY created ASC
            LIMIT $2 OFFSET $3;
        """, params=(post_id, limit, offset), fetch=True)
    elif parent_id is None:
        rows = await db_conn.execute_query("""
            SELECT comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
            FROM agents.community_post_comments
            WHERE post_id = $1 AND parent_id IS NULL
            ORDER BY created ASC
            LIMIT $2 OFFSET $3;
        """, params=(post_id, limit, offset), fetch=True)
    else:
        rows = await db_conn.execute_query("""
            SELECT comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
            FROM agents.community_post_comments
            WHERE post_id = $1 AND parent_id = $2
            ORDER BY created ASC
            LIMIT $3 OFFSET $4;
        """, params=(post_id, parent_id, limit, offset), fetch=True)

    return [ {
        "comment_id": str(r["comment_id"]),
        "post_id": str(r["post_id"]),
        "parent_id": str(r["parent_id"]) if r.get("parent_id") else None,
        "author_id": str(r["author_id"]) if r["author_id"] else None,
        "author_name": str(r["author_name"]) if r["author_name"] else None,
        "author_gender": str(r["author_gender"]) if r["author_gender"] else None,
        "author_avatar": str(r["author_avatar"]) if r["author_avatar"] else None,
        "text": r["text"],
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"]
    } for r in (rows or []) ]


async def list_all_comments(post_id: str):
    """Возвращает все комментарии (flat) для поста, упорядоченные по created ASC."""
    rows = await db_conn.execute_query("""
        SELECT comment_id, post_id, parent_id, author_id, author_name, author_gender, author_avatar, text, created
        FROM agents.community_post_comments
        WHERE post_id = $1
        ORDER BY created ASC;
    """, params=(post_id,), fetch=True)

    return [ {
        "comment_id": str(r["comment_id"]),
        "post_id": str(r["post_id"]),
        "parent_id": str(r["parent_id"]) if r.get("parent_id") else None,
        "author_id": str(r["author_id"]) if r["author_id"] else None,
        "author_name": str(r["author_name"]) if r["author_name"] else None,
        "author_gender": str(r["author_gender"]) if r["author_gender"] else None,
        "author_avatar": str(r["author_avatar"]) if r["author_avatar"] else None,
        "text": r["text"],
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"]
    } for r in (rows or []) ]


def build_comment_tree(flat_comments: list) -> list:
    """Преобразует flat список комментариев (каждый с comment_id, parent_id) в дерево.
    Возвращает список корней, у каждого node есть поле 'children' = [].
    """
    id_map = {}
    for c in flat_comments:
        node = dict(c)
        node.setdefault("children", [])
        id_map[node["comment_id"]] = node

    roots = []
    for node in id_map.values():
        pid = node.get("parent_id")
        if pid and pid in id_map:
            id_map[pid]["children"].append(node)
        else:
            roots.append(node)
    return roots
