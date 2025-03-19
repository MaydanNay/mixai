from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

# Указываем, что шаблоны находятся в папке "templates"
templates = Jinja2Templates(directory="templates")

def home(router: APIRouter):
    @router.get("/", response_class=HTMLResponse)
    async def root(request: Request):
        # Рендерим шаблон home.html с контекстом, содержащим объект request
        return templates.TemplateResponse("home.html", {"request": request})
