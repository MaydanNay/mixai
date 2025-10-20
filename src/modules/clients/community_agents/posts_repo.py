import uuid
import json
from typing import Optional, List, Dict, Any

from src.database.db_connection import db_conn

def _record_to_dict(r: Any) -> Dict[str, Any]:
    return {
        "id": str(r["id"]),
        "content": r["content"],
        "access": r["access"],
        "request_type": r["request_type"],
        "attachments": r["attachments"] if r["attachments"] is not None else [],
        "created": r["created"].isoformat() if hasattr(r["created"], "isoformat") else r["created"],
        "like_count": int(r["like_count"]),
        "dislike_count": int(r["dislike_count"]),
        "comment_count": int(r["comment_count"]),
        "broadcast_task": r["broadcast_task"],
    }

async def create_post(
    post_id: str | uuid.UUID,
    thread_id: str | uuid.UUID,
    content: str,
    access: str = "public",
    request_type: str = "other",
    attachments: Optional[List[Dict]] = None,
    broadcast_task: Optional[str] = None,
) -> Dict:
    attachments_json = attachments or []
    rows = await db_conn.execute_query("""
        INSERT INTO agents.community_posts (
            id, content, access, request_type, attachments, broadcast_task
        ) VALUES ($1, $2, $3, $4, $5::jsonb, $6)
        RETURNING id, content, access, request_type, attachments, created, like_count, dislike_count, comment_count, broadcast_task;
    """, params=(post_id, content, access, request_type, json.dumps(attachments_json), broadcast_task), fetch=True)
    if not rows:
        raise RuntimeError("insert failed")
    return _record_to_dict(rows[0])

async def get_post(post_id: str) -> Optional[Dict]:
    sql = """
    SELECT id, content, access, request_type, attachments, created, like_count, dislike_count, comment_count, broadcast_task
    FROM agents.community_posts WHERE id = $1;
    """
    rows = await db_conn.execute_query(sql, params=(post_id,), fetch=True)
    if not rows:
        return None
    return _record_to_dict(rows[0])

async def list_posts(limit: int = 50, offset: int = 0) -> List[Dict]:
    sql = """
    SELECT id, content, access, request_type, attachments, created, like_count, dislike_count, comment_count, broadcast_task
    FROM agents.community_posts
    ORDER BY created DESC
    LIMIT $1 OFFSET $2;
    """
    rows = await db_conn.execute_query(sql, params=(limit, offset), fetch=True)
    return [_record_to_dict(r) for r in (rows or [])]
