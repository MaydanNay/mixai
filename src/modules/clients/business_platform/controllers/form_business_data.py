from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def form_business_data(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/form-1", response_class=HTMLResponse)
    async def form_1(request: Request):
        return templates.TemplateResponse("/forms/form-1.html", {"request": request})
      
    @business_router.get("/form-2", response_class=HTMLResponse)
    async def form_2(request: Request):
        return templates.TemplateResponse("/forms/form-2.html", {"request": request})
    
    @business_router.get("/form-3", response_class=HTMLResponse)
    async def form_3(request: Request):
        return templates.TemplateResponse("/forms/form-3.html", {"request": request})
    
    @business_router.get("/form-4", response_class=HTMLResponse)
    async def form_4(request: Request):
        return templates.TemplateResponse("/forms/form-4.html", {"request": request})