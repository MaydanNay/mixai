from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def social_media(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/social-media", response_class=HTMLResponse)
    async def social_media(request: Request):
        return templates.TemplateResponse("/social-media.html", {"request": request})
    
    @business_router.get("/business/instagram", response_class=HTMLResponse)
    async def get_instagram(request: Request):
        return templates.TemplateResponse("/instagram.html", {"request": request})
    
    @business_router.get("/business/whatsapp", response_class=HTMLResponse)
    async def get_whatsapp(request: Request):
        return templates.TemplateResponse("/whatsapp.html", {"request": request})