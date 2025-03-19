from typing import Dict
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

templates = Jinja2Templates(directory="templates/auth_bot")

# Модель данных, описывающая информацию о бизнесе, теперь с bot_id
class BusinessInfo(BaseModel):
    bot_id: str            # Bot ID
    ai: str                # Вид AI-сотрудника (рус)
    ai_en: str             # Вид AI-сотрудника (англ)
    name: str              # Название компании
    niche: str             # Ниша компании
    info_business: str     # Чем занимается компания
    product_name: str      # Название продукта
    kaspi_red: str         # Информация по Kaspi Red
    product: str           # Описание продукта, преимущества и т.д.
    product_details: str   # Дополнительные детали о продукте
    pay: str               # Способы оплаты
    working_time: str      # Режим работы
    phone: str             # Контактный телефон
    wa: str                # Ссылка на WhatsApp
    web: str               # Ссылка на сайт
    mxrkz_web: str         # Ссылка на сайт внутри mxr
    insta: str             # Ссылка на Instagram

# Хранилище для данных (in-memory, только для примера)
business_data: Dict[str, BusinessInfo] = {}

def bot(router: APIRouter):

    # GET эндпоинт для отображения формы создания записи (index.html)
    @router.get("/bot/create", response_class=HTMLResponse)
    async def bot_create(request: Request):
        return templates.TemplateResponse("bot_create.html", {"request": request})

    # POST эндпоинт для создания новой записи
    @router.post("/bot", response_class=HTMLResponse)
    async def post_bot(
        request: Request,
        bot_id: str = Form(...),
        ai: str = Form(...),
        ai_en: str = Form(...),
        name: str = Form(...),
        niche: str = Form(...),
        info_business: str = Form(...),
        product_name: str = Form(...),
        kaspi_red: str = Form(...),
        product: str = Form(...),
        product_details: str = Form(...),
        pay: str = Form(...),
        working_time: str = Form(...),
        phone: str = Form(...),
        wa: str = Form(...),
        web: str = Form(...),
        mxrkz_web: str = Form(...),
        insta: str = Form(...),
    ):
        if bot_id in business_data:
            raise HTTPException(status_code=400, detail="Запись с таким bot_id уже существует")
        new_info = BusinessInfo(
            bot_id=bot_id,
            ai=ai,
            ai_en=ai_en,
            name=name,
            niche=niche,
            info_business=info_business,
            product_name=product_name,
            kaspi_red=kaspi_red,
            product=product,
            product_details=product_details,
            pay=pay,
            working_time=working_time,
            phone=phone,
            wa=wa,
            web=web,
            mxrkz_web=mxrkz_web,
            insta=insta,
        )
        business_data[bot_id] = new_info
        return RedirectResponse(url=f"/bot/{bot_id}", status_code=303)

    # GET эндпоинт для получения данных по bot_id
    @router.get("/bot/{bot_id}", response_class=HTMLResponse)
    async def get_bot(bot_id: str, request: Request):
        if bot_id not in business_data:
            raise HTTPException(status_code=404, detail="Информация о бизнесе не найдена")
        return templates.TemplateResponse("bot.html", {
            "request": request,
            "data": business_data[bot_id]
        })

    # GET эндпоинт для отображения формы редактирования данных по bot_id
    @router.get("/bot/edit/{bot_id}", response_class=HTMLResponse)
    async def get_bot_edit(bot_id: str, request: Request):
        if bot_id not in business_data:
            raise HTTPException(status_code=404, detail="Информация о бизнесе не найдена")
        return templates.TemplateResponse("bot_edit.html", {
            "request": request,
            "data": business_data[bot_id]
        })

    # POST эндпоинт для редактирования данных по bot_id
    @router.post("/bot/edit/{bot_id}", response_class=HTMLResponse)
    async def post_bot_edit(
        bot_id: str,
        request: Request,
        ai: str = Form(...),
        ai_en: str = Form(...),
        name: str = Form(...),
        niche: str = Form(...),
        info_business: str = Form(...),
        product_name: str = Form(...),
        kaspi_red: str = Form(...),
        product: str = Form(...),
        product_details: str = Form(...),
        pay: str = Form(...),
        working_time: str = Form(...),
        phone: str = Form(...),
        wa: str = Form(...),
        web: str = Form(...),
        mxrkz_web: str = Form(...),
        insta: str = Form(...),
    ):
        if bot_id not in business_data:
            raise HTTPException(status_code=404, detail="Информация о бизнесе не найдена")
        updated_info = BusinessInfo(
            bot_id=bot_id,
            ai=ai,
            ai_en=ai_en,
            name=name,
            niche=niche,
            info_business=info_business,
            product_name=product_name,
            kaspi_red=kaspi_red,
            product=product,
            product_details=product_details,
            pay=pay,
            working_time=working_time,
            phone=phone,
            wa=wa,
            web=web,
            mxrkz_web=mxrkz_web,
            insta=insta,
        )
        business_data[bot_id] = updated_info
        return templates.TemplateResponse("bot_edit.html", {
            "request": request,
            "message": "Информация о бизнесе успешно обновлена",
            "data": updated_info
        })
