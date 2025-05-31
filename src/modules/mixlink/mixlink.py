import os
import json
from typing import Dict
from pydantic import BaseModel
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

data_cache: Dict[str, dict] = {}
upload_dir = "uploads"
os.makedirs(upload_dir, exist_ok=True)

class MixLinkData(BaseModel):
    title: str
    description: str
    links: list
    widgets: dict
    avatar: str = None
    cover: str = None
    products: list = []

def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/shop", response_class=HTMLResponse)
    async def get_shop(request: Request):
        return templates.TemplateResponse("basic/html/shop.html", {"request": request})

    @mix_link.get("/shop/{title}/products")
    async def get_products(title: str):
        if title not in data_cache:
            raise HTTPException(404, "Страница не найдена")
        return data_cache[title].get("products", [])

    @mix_link.post("/mixlink/{title}/products")
    async def add_product(title: str, product: dict):
        if title not in data_cache:
            raise HTTPException(404, "Страница не найдена")
        data_cache[title]["products"].append(product)
        return {"status": "ok"}

    @mix_link.get("/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request):
        return templates.TemplateResponse("basic/html/0.2.html", {"request": request})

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
        links: str = Form(...),
        widgets: str = Form(...),
        products: str = Form(...),
        avatar: UploadFile = File(None),
        cover: UploadFile = File(None)
    ):
        data = {
            "title": title,
            "description": description,
            "links": json.loads(links),
            "widgets": json.loads(widgets),
            "products": json.loads(products),
            "avatar": None,
            "cover": None
        }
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
        return {"status": "ok", "url": f"/mixlink/{title}"}

    @mix_link.get("/{title}", response_class=HTMLResponse)
    async def get_mixlink(request: Request, title: str):
        if title not in data_cache:
            raise HTTPException(404, "Страница не найдена")
        context = data_cache[title]
        return templates.TemplateResponse("basic/html/0.2.html", {
            "request": request,
            "title": context["title"],
            "description": context["description"],
            "links": context["links"],
            "widgets": context["widgets"],
            "avatar": context["avatar"],
            "cover": context["cover"],
            "products": context["products"]
        })