import uuid
import json
from typing import Optional, List, Dict, Any

from src.database.db_connection import db_conn

def _record_to_dict(r: Any) -> Dict[str, Any]:
    return {
        "id": str(r["post_id"]),
        "thread_id": str(r["thread_id"]),
        "content": r["content"],
        "access": r["access"],
        "request_type": r["request_type"],
        "attachments": r["attachments"] if r["attachments"] is not None else [],
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"],
        "like_count": int(r["like_count"]),
        "dislike_count": int(r["dislike_count"]),
        "comment_count": int(r["comment_count"]),
        "broadcast_task": r["task_id"],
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



async def list_comments(post_id: str, limit: int = 100, offset: int = 0):
    rows = await db_conn.execute_query("""
        SELECT comment_id, post_id, author_id, text, created
        FROM agents.community_post_comments
        WHERE post_id = $1
        ORDER BY created ASC
        LIMIT $2 OFFSET $3;
    """, params=(post_id, limit, offset), fetch=True)
    return [ {
        "id": str(r["comment_id"]),
        "post_id": str(r["post_id"]),
        "author_id": str(r["author_id"]) if r["author_id"] else None,
        "text": r["text"],
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"]
    } for r in (rows or []) ]


async def create_comment(post_id: str, author_id: str | None, text: str):
    rows = await db_conn.execute_query("""
        BEGIN;
        INSERT INTO agents.community_post_comments (
            post_id, author_id, text
        ) VALUES ($1, $2, $3)
            RETURNING comment_id, created;
        UPDATE agents.community_posts
            SET comment_count = comment_count + 1
        WHERE post_id = $1;
        COMMIT;
    """, params=(post_id, author_id, text), fetch=True
    )
    if not rows:
        raise RuntimeError("insert comment failed")
    r = rows[0]
    return {"id": str(r["comment_id"]), "created": r["created"].isoformat()}


async def toggle_reaction(post_id: str, user_id: str, reaction: int):
    rows = await db_conn.execute_query("""
        BEGIN;
            SELECT reaction 
            FROM agents.community_post_reactions 
            WHERE post_id = $1 AND user_id = $2 
            FOR UPDATE;
    """, params=(post_id, user_id), fetch=True)

    cur = rows[0]["reaction"] if rows and rows[0] else None
    if cur is None:
        await db_conn.execute_query("""
            INSERT INTO agents.community_post_reactions (
                post_id, user_id, reaction
            ) VALUES ($1, $2, $3);
            UPDATE agents.community_posts
                SET like_count = like_count + CASE WHEN $3 = 1 THEN 1 ELSE 0 END,
                    dislike_count = dislike_count + CASE WHEN $3 = -1 THEN 1 ELSE 0 END
            WHERE post_id = $1;
            COMMIT;
        """, params=(post_id, user_id, reaction), fetch=False)
        return {"action": "added", "reaction": reaction}
    
    if int(cur) == reaction:
        await db_conn.execute_query("""
            DELETE FROM agents.community_post_reactions 
            WHERE post_id = $1 AND user_id = $2;
            UPDATE agents.community_posts
                SET like_count = like_count - CASE WHEN $3 = 1 THEN 1 ELSE 0 END,
                    dislike_count = dislike_count - CASE WHEN $3 = -1 THEN 1 ELSE 0 END
            WHERE post_id = $1;
            COMMIT;
        """, params=(post_id, user_id, reaction), fetch=False)
        return {"action": "removed", "reaction": reaction}
    
    cur_int = int(cur)
    delta_like = (1 if reaction == 1 else 0) - (1 if cur_int == 1 else 0)
    delta_dislike = (1 if reaction == -1 else 0) - (1 if cur_int == -1 else 0)

    await db_conn.execute_query("""
        UPDATE agents.community_post_reactions
            SET reaction = $3, created = now()
        WHERE post_id = $1 AND user_id = $2;
        
        UPDATE agents.community_posts
            SET like_count = like_count + $4,
                dislike_count = dislike_count + $5
        WHERE post_id = $1;
        COMMIT;
    """, params=(post_id, user_id, reaction, delta_like, delta_dislike), fetch=False)

    return {"action":"switched","from":cur,"to":reaction}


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


async def create_comment_for_task(task_id: str, author_id: Optional[str], text: str):
    """Находит пост по task_id, создает комментарий и инкрементирует comment_count в транзакции.
    Возвращает созданный comment record (id, post_id, author_id, text, created).
    """
    post_id = await get_post_id_by_task(task_id)
    if not post_id:
        raise RuntimeError("post_for_task_not_found")

    # используем транзакцию, чтобы comment + счётчик были атомарны
    rows = await db_conn.execute_query("""
        BEGIN;
        INSERT INTO agents.community_post_comments (post_id, author_id, text)
            VALUES ($1, $2, $3)
            RETURNING comment_id, created;
        UPDATE agents.community_posts
            SET comment_count = comment_count + 1
        WHERE post_id = $1;
        COMMIT;
    """, params=(post_id, author_id, text), fetch=True)
    if not rows:
        raise RuntimeError("create_comment_failed")
    r = rows[0]
    return {
        "id": str(r["comment_id"]),
        "post_id": post_id,
        "author_id": author_id,
        "text": text,
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"]
    }
