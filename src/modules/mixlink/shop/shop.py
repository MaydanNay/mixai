import os
import json
from typing import Dict
from pydantic import BaseModel
from fastapi import APIRouter, File, Form, Request, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

# data_cache: Dict[str, dict] = {}
# upload_dir = "uploads"
# os.makedirs(upload_dir, exist_ok=True)

def shop(shop: APIRouter, templates: Jinja2Templates):
    @shop.get("/business/shop", response_class=HTMLResponse)
    async def get_shop(request: Request):
        return templates.TemplateResponse("mixlink/shop/shop.html", {"request": request})
    
    # @business_router.get("/shop/{title}/products")
    # async def get_products(title: str):
    #     if title not in data_cache:
    #         raise HTTPException(404, "Страница shop/{title}/products не найдена")
    #     return data_cache[title].get("products", [])

    # @business_router.post("/shop/{title}/products")
    # async def add_product(title: str, product: dict):
    #     if title not in data_cache:
    #         raise HTTPException(404, "Страница /shop/{title}/products не найдена")
    #     data_cache[title]["products"].append(product)
    #     return {"status": "ok"}