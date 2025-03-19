from fastapi import Request
from fastapi.responses import HTMLResponse

async def cabinet(auth_router, templates):
    @auth_router.get("/cabinet", response_class=HTMLResponse)
    async def cabinet(request: Request):
        # Здесь можно выполнить запросы к БД для получения актуальных данных
        total_clients = 10          # Общее количество клиентов
        monthly_profit = 5000       # Моя прибыль в месяц

        # Шаблон "cabinet.html" должен отображать полученные данные и содержать две кнопки:
        # 1) Мои клиентов (ссылка, например, на /clients)
        # 2) Создать клиента (ссылка, например, на /clients/create)
        return templates.TemplateResponse("cabinet.html", {
            "request": request,
            "total_clients": total_clients,
            "monthly_profit": monthly_profit
        })
