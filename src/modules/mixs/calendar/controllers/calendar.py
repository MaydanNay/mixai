from fastapi import APIRouter, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from datetime import datetime, timedelta, date
import calendar as cal_module

# Хранилище событий в памяти. Ключ – кортеж (год, месяц, день)
events_storage = {}

def generate_calendar(year: int, month: int):
    return cal_module.monthcalendar(year, month)

def tool_calendar(mixs_router: APIRouter, templates: Jinja2Templates):
    @mixs_router.get("/calendar", response_class=HTMLResponse)
    async def read_calendar(
        request: Request,
        view: str = "month",
        year: int = datetime.now().year,
        month: int = datetime.now().month,
        day: int = datetime.now().day
    ):
        if view == "month":
            cal = generate_calendar(year, month)
            return templates.TemplateResponse("calendar.html", {
                "request": request,
                "year": year,
                "month": month,
                "calendar": cal,
                "events": events_storage,
                "day": day,
                "view": view
            })
        elif view == "week":
            current_date = date(year, month, day)
            start_of_week = current_date - timedelta(days=current_date.weekday())
            week_dates = [start_of_week + timedelta(days=i) for i in range(7)]
            return templates.TemplateResponse("week.html", {
                "request": request,
                "week_dates": week_dates,
                "events": events_storage,
                "view": view
            })
        elif view == "day":
            return templates.TemplateResponse("day.html", {
                "request": request,
                "year": year,
                "month": month,
                "day": day,
                "events": events_storage,
                "view": view
            })

    @mixs_router.get("/calendar/add", response_class=HTMLResponse)
    async def add_event_form(request: Request, year: int, month: int, day: int):
        return templates.TemplateResponse("add_event.html", {
            "request": request,
            "year": year,
            "month": month,
            "day": day
        })

    @mixs_router.post("/calendar/add")
    async def add_event(
        request: Request,
        year: int = Form(...),
        month: int = Form(...),
        day: int = Form(...),
        title: str = Form(...),
        description: str = Form(...),
        event_datetime: str = Form(...)
    ):
        # event_datetime приходит в формате "YYYY-MM-DDThh:mm"
        event_dt = datetime.fromisoformat(event_datetime)
        key = (event_dt.year, event_dt.month, event_dt.day)
        if key not in events_storage:
            events_storage[key] = []
        events_storage[key].append({
            "title": title,
            "description": description,
            "time": event_dt.time().strftime("%H:%M")
        })
        # После добавления возвращаемся в вид "Месяц"
        url = f"/calendar?view=month&year={year}&month={month}"
        return RedirectResponse(url=url, status_code=303)
