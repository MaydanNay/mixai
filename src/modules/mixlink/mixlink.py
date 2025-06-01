import logging
import os
import json
from typing import Dict
from pydantic import BaseModel
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi import APIRouter, Cookie, Depends, Request, Response, HTTPException

from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

data_cache: Dict[str, dict] = {}
upload_dir = "uploads"
os.makedirs(upload_dir, exist_ok=True)

class MixLinkData(BaseModel):
    title: str
    description: str
    avatar: str = None
    cover: str = None

def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request, current_user: dict = Depends(get_current_user_optional)):
        try:
            if current_user:
                logging.info(f"=== current_user получен ===")
                logging.info(current_user)

                return templates.TemplateResponse("basic/html/main.html", {
                    "request": request,
                    "mxr": current_user.get("mxr") if current_user.get("mxr") is not None else "mxr.kz/",
                    # "cover_image": current_user.get("business_profile_cover_image") if current_user.get("business_profile_cover_image") is not None else "",
                    # "avatar_image": current_user.get("business_profile_avatar_image")
                })
        except Exception as e:
            logging.error(f"Ошибка получения данных из куки: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка получения данных из куки: {str(e)}")

    @mix_link.post("/mixlink/upload_image")
    async def upload_image(file: UploadFile = File(...)):
        filename = file.filename
        path = os.path.join(upload_dir, filename)
        with open(path, "wb") as f:
            f.write(await file.read())
        return {"filename": filename}

    @mix_link.post("/mixlink/save")
    async def save_mixlink(
        title: str = Form(...),
        description: str = Form(...),
        avatar: UploadFile = File(None),
        cover: UploadFile = File(None)
    ):
        data = {
            "title": title,
            "description": description,
            "avatar": None,
            "cover": None
        }
        logging.info(f"data: {data}")

        if avatar:
            avatar_path = os.path.join(upload_dir, avatar.filename)
            with open(avatar_path, "wb") as f:
                f.write(await avatar.read())
            data["avatar"] = avatar_path
        if cover:
            cover_path = os.path.join(upload_dir, cover.filename)
            with open(cover_path, "wb") as f:
                f.write(await cover.read())
            data["cover"] = cover_path
        if title in data_cache:
            raise HTTPException(status_code=400, detail="Title already exists")
        data_cache[title] = data
        return {"status": "ok", "url": f"/{title}"}