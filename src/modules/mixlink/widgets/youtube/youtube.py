import logging
import re
import json
import uuid
from typing import Optional
from fastapi import APIRouter, Form, HTTPException, Depends
from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

def extract_youtube_id(url: str) -> Optional[str]:
    reg = re.compile(r'(?:youtu\.be/|v=|/embed/|shorts/|watch\?v=)([A-Za-z0-9_-]{11})')
    m = reg.search(url)
    return m.group(1) if m else None

def youtube(mix_link: APIRouter, templates):
    @mix_link.post("/mixlink/save-youtube-block")
    async def save_youtube_block(
        url: str = Form(...),
        display_type: str = Form(...), 
        block_id: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_user_optional),
    ):
        if current_user is None:
            raise HTTPException(401, "Неавторизованный")
        business_id = current_user["business_id"]

        logging.info(f"{url}")
        
        video_id = extract_youtube_id(url)
        if not video_id:
            raise HTTPException(400, "Неправильная ссылка на YouTube")

        # Получаем текущие блоки
        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (business_id,))
        raw = row[0].get("business_blocks") if row else None
        try:
            existing_blocks = json.loads(raw) if raw else []
        except json.JSONDecodeError:
            existing_blocks = []

        if block_id:
            block = next((b for b in existing_blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(404, "Блок не найден")
            block["url"] = url
            block["video_id"] = video_id
            block["display_type"] = display_type
        else:
            # Перед вставкой: перебираем все существующие и смещаем их order+1
            for b in existing_blocks:
                if b.get("order") is not None:
                    b["order"] += 1

            new_youtube_block = {
                "id": str(uuid.uuid4()),
                "type": "youtube",
                "url": url,
                "video_id": video_id,
                "display_type": display_type,
                "order": 0
            }
            existing_blocks.append(new_youtube_block)

        # Сохраняем обратно
        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_blocks = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(existing_blocks)), fetch=False)

        return {"url": "/mixlink"}


    # @mix_link.delete("/mixlink/delete-youtube-block")
    # async def delete_youtube_block(
    #     block_id: str,
    #     current_user: dict = Depends(get_current_user_optional),
    # ):
    #     if current_user is None:
    #         raise HTTPException(401, "Неавторизованный")
    #     business_id = current_user["business_id"]

    #     # Достаём текущие блоки
    #     row = await db_conn.execute_query("""
    #         SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
    #     """, (business_id,))
    #     raw = row[0].get("business_blocks") if row else None
    #     try:
    #         existing_blocks = json.loads(raw) if raw else []
    #     except json.JSONDecodeError:
    #         existing_blocks = []

    #     block = next((b for b in existing_blocks if b.get("id") == block_id), None)
    #     if not block:
    #         raise HTTPException(404, "Блок не найден")
    #     existing_blocks.remove(block)

    #     # Переустановим корректный order у оставшихся:
    #     for idx, b in enumerate(sorted(existing_blocks, key=lambda x: (x.get("order") is None, x.get("order") or 0))):
    #         b["order"] = idx
            
    #     await db_conn.execute_query("""
    #         UPDATE managers_and_businesses.businesses
    #         SET business_blocks = $2
    #         WHERE business_id = $1
    #     """, (business_id, json.dumps(existing_blocks)), fetch=False)

    #     return {"status": "ok"}
