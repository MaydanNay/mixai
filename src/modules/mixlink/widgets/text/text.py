import io
import os
import json
import uuid
import logging
import validators
from PIL import Image
from urllib.parse import urlparse
from typing import Dict, List, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile, Depends

from src.database.db_connection import db_conn
from src.modules.bots.utils.process_user_image import resize_image, compress_image
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional


def text(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.post("/mixlink/save_text_block")
    async def save_text_block(
        request: Request,
        title: str = Form(...),
        description: str = Form(...),
        align: str = Form(...),
        size: str = Form(...),
        block_id: Optional[str] = Form(None),
        current_user: dict = Depends(get_current_user_optional)
    ):
        # Проверка авторизации
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        # Получение существующих блоков из базы данных
        existing_blocks = []
        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks = json.loads(raw)
                except json.JSONDecodeError:
                    existing_blocks = []
            elif isinstance(raw, list):
                existing_blocks = raw
        else:
            existing_blocks = []

        # Обновление или создание нового блока
        if block_id:
            block = next((b for b in existing_blocks if b.get("id") == block_id), None)
            if not block:
                raise HTTPException(status_code=404, detail="Блок не найден")
            block["title"] = title
            block["description"] = description
            block["align"] = align
            block["size"] = size
        else:
            new_block = {
                "id": str(uuid.uuid4()),
                "type": "text",
                "title": title,
                "description": description,
                "align": align,
                "size": size
            }
            existing_blocks.append(new_block)

        # Сохранение обновленного списка блоков в базу данных
        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_blocks = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(existing_blocks)), fetch=False)

        return {"url": "/business/mixlink"}


    @mix_link.delete("/mixlink/delete_text_block")
    async def delete_block(
        id: str,
        current_user: dict = Depends(get_current_user_optional)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Неавторизованный")
        business_id = current_user.get("business_id")

        existing_blocks = []
        row = await db_conn.execute_query("""
            SELECT business_blocks FROM managers_and_businesses.businesses WHERE business_id = $1
        """, (business_id,))
        if row and row[0].get("business_blocks") is not None:
            raw = row[0]["business_blocks"]
            if isinstance(raw, str):
                try:
                    existing_blocks = json.loads(raw)
                except json.JSONDecodeError:
                    existing_blocks = []
            elif isinstance(raw, list):
                existing_blocks = raw

        block_to_delete = next((b for b in existing_blocks if b.get("id") == id), None)
        if not block_to_delete:
            raise HTTPException(status_code=404, detail="Блок не найден")

        existing_blocks.remove(block_to_delete)

        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
            SET business_blocks = $2
            WHERE business_id = $1
        """, (business_id, json.dumps(existing_blocks)), fetch=False)

        return {"status": "ok"}