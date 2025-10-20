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
        ORDER BY created DESC
        LIMIT $1 OFFSET $2;
    """, params=(limit, offset), fetch=True)
    return [_record_to_dict(r) for r in (rows or [])]
