# from fastapi import APIRouter, Request
# from fastapi.responses import HTMLResponse
# from fastapi.templating import Jinja2Templates

# def connect_crm(business_router: APIRouter, templates: Jinja2Templates):
#     @business_router.get("/business/shop", response_class=HTMLResponse)
#     async def connect_crm(request: Request):
#         return templates.TemplateResponse("connect-crm.html", {"request": request})