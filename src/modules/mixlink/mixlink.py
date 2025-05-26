from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

def mix_link(mix_link: APIRouter, templates: Jinja2Templates):
    @mix_link.get("/mixlink", response_class=HTMLResponse)
    async def get_mix_link(request: Request):
        return templates.TemplateResponse("basic/html/0.2.html", {"request": request})