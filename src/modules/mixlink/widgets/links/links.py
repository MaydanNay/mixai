import json
from urllib.parse import urlparse
from fastapi import APIRouter, Form, Request, HTTPException, Depends

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

def links(mix_link: APIRouter, templates):
    @mix_link.post("/mixlink/save_links")
    async def save_links(
        request: Request,
        links: str = Form(...),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Парсим JSON
        try:
            links_list = json.loads(links)
            for link in links_list:
                result = urlparse(link["url"])
                if not all([result.scheme, result.netloc]):
                    raise HTTPException(status_code=400, detail="Некорректный URL")
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Неверный формат ссылок")

        # Сохраняем в колонку business_links
        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_links = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(links_list)), fetch=False)

        return {"status": "ok"}
