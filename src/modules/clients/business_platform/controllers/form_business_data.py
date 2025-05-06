# form_business_data.py
from fastapi import APIRouter, HTTPException, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import Column, select

from src.modules.bots.models.business_data import (
    BusinessDataORM,
    BusinessDataBase,
    BusinessDataStep2,
    BusinessDataStep3,
    BusinessDataStep4,
)
from src.database.database import get_db


def form_business_data(business_router: APIRouter, templates: Jinja2Templates):
    # ==== Шаг 1 ====
    @business_router.get("/form-1", response_class=HTMLResponse)
    async def form_1(request: Request, templates: Jinja2Templates):
        return templates.TemplateResponse("forms/form-1.html", {"request": request})

    @business_router.post("/form-1")
    async def form_1_post(
        request: Request,
        business_name: str = Form(...),
        business_niche: str = Form(...),
        business_description: Optional[str] = Form(None),
        business_address: str = Form(...),
        db: AsyncSession = Depends(get_db),
    ):
        # Валидируем
        data = BusinessDataBase(
            business_name=business_name,
            business_niche=business_niche,
            business_description=business_description,
            business_address=business_address,
        )
        # Создаём ORM-объект
        biz = BusinessDataORM(**data.model_dump(exclude_none=True))
        db.add(biz)
        await db.commit()
        await db.refresh(biz)

        # Передаём biz_id в следующий шаг
        return RedirectResponse(f"/form-2?biz_id={biz.id}", status_code=303)

    # ==== Шаг 2 ====
    @business_router.get("/form-2", response_class=HTMLResponse)
    async def form_2(request: Request, biz_id: int, templates: Jinja2Templates, db: AsyncSession = Depends(get_db)):
        biz = await db.get(BusinessDataORM, biz_id)
        return templates.TemplateResponse("forms/form-2.html", {"request": request, "biz": biz})

    @business_router.post("/form-2")
    async def form_2_post(
        request: Request,
        biz_id: int = Form(...),
        business_hours: Optional[str] = Form(None),
        business_days: Optional[List[str]] = Form(None),
        business_delivery: Optional[List[str]] = Form(None),
        business_payment: Optional[List[str]] = Form(None),
        business_payment_type: Optional[List[str]] = Form(None),
        db: AsyncSession = Depends(get_db),
    ):
        biz = await db.get(BusinessDataORM, biz_id)
        step2 = BusinessDataStep2(
            business_hours=business_hours,
            business_days=business_days,
            business_delivery=business_delivery,
            business_payment=business_payment,
            business_payment_type=business_payment_type,
        )
        biz.business_hours = step2.business_hours
        biz.business_days = step2.business_days
        biz.business_delivery = step2.business_delivery
        biz.business_payment = step2.business_payment
        biz.business_payment_type = step2.business_payment_type

        await db.commit()
        return RedirectResponse(f"/form-3?biz_id={biz.id}", status_code=303)

    # ==== Шаг 3 ====
    @business_router.get("/form-3", response_class=HTMLResponse)
    async def form_3(request: Request, biz_id: int, templates: Jinja2Templates, db: AsyncSession = Depends(get_db)):
        biz = await db.get(BusinessDataORM, biz_id)
        return templates.TemplateResponse("forms/form-3.html", {"request": request, "biz": biz})

    @business_router.post("/form-3")
    async def form_3_post(
        request: Request,
        biz_id: int = Form(...),
        business_phone: Optional[str] = Form(None),
        business_website: Optional[str] = Form(None),
        business_instagram: Optional[str] = Form(None),
        business_whatsapp: Optional[str] = Form(None),
        business_telegram: Optional[str] = Form(None),
        db: AsyncSession = Depends(get_db),
    ):
        biz = await db.get(BusinessDataORM, biz_id)
        step3 = BusinessDataStep3(
            business_phone=business_phone,
            business_website=business_website,
            business_instagram=business_instagram,
            business_whatsapp=business_whatsapp,
            business_telegram=business_telegram,
        )
        for field, value in step3.model_dump(exclude_none=True).items():
            setattr(biz, field, value)

        await db.commit()
        return RedirectResponse(f"/form-4?biz_id={biz.id}", status_code=303)

    # ==== Шаг 4 ====
    @business_router.get("/form-4", response_class=HTMLResponse)
    async def form_4(request: Request, biz_id: int, templates: Jinja2Templates, db: AsyncSession = Depends(get_db)):
        biz = await db.get(BusinessDataORM, biz_id)
        return templates.TemplateResponse("forms/form-4.html", {"request": request, "biz": biz})

    @business_router.post("/form-4")
    async def form_4_post(
        request: Request,
        biz_id: int = Form(...),
        bot_name: str = Form(...),
        bot_style: str = Form(...),
        db: AsyncSession = Depends(get_db),
    ):
        biz = await db.get(BusinessDataORM, biz_id)
        if biz is None:
            raise HTTPException(status_code=404, detail="Business not found")
        
        # Сохраняем настройки бота
        biz.bot_name = bot_name
        biz.bot_style = bot_style

        await db.commit()
        return RedirectResponse("/ai-agent", status_code=303)
