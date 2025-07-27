import json
from urllib.parse import urlparse
from fastapi import APIRouter, Form, Request, HTTPException, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def links(mix_link: APIRouter, templates):
    @mix_link.post("/mixlink/save_links")
    async def save_links(
        request: Request,
        links: str = Form(...),
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        
        user_id = current_user.get("user_id")

        try:
            links_list = json.loads(links)
            for link in links_list:
                result = urlparse(link["url"])
                if not all([result.scheme, result.netloc]):
                    raise HTTPException(status_code=400, detail="Некорректный URL")
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Неверный формат ссылок")

        # Сохраняем в колонку links
        await db_conn.execute_query("""
            UPDATE mxr.mixlink
            SET links = $2
            WHERE user_id = $1
        """, (user_id, json.dumps(links_list)), fetch=False)

        return {"status": "ok"}
