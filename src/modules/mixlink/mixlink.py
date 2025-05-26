from typing import Dict
from pydantic import BaseModel
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Request, Body, HTTPException

# временный in-memory «кеш»
data_cache: Dict[str, dict] = {}

class MixLinkData(BaseModel):
    userId: str
    title: str
    description: str
    links: list
    widgets: dict
    avatar: str = None
    cover: str = None

    
def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request):
        return templates.TemplateResponse("basic/html/0.2.html", {"request": request})
    
    @mix_link.get("/mixlink/shop/order", response_class=HTMLResponse)
    async def get_shop_order(request: Request):
        return templates.TemplateResponse("basic/html/checkout-widget.html", {"request": request})
    
    @mix_link.post("/mixlink/save")
    async def save_mixlink(data: MixLinkData = Body(...)):
        data_cache[data.userId] = data.dict()
        return {"status": "ok", "url": f"/mixlink/{data.userId}"}

    @mix_link.get("/mixlink/{user_id}", response_class=HTMLResponse)
    async def get_mixlink(request: Request, user_id: str):
        if user_id not in data_cache:
            raise HTTPException(404, "Страница не найдена")
        context = data_cache[user_id]
        return templates.TemplateResponse("basic/html/0.2.html", {
            "request": request,
            "title": context["title"],
            "description": context["description"],
            "links": context["links"],
            "widgets": context["widgets"],
            "avatar": context["avatar"],
            "cover": context["cover"]
        })
