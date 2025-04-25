from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from src.modules.bots.AI_Consultant.a2a.agent_server import agent_app as foryouflowers_app
from src.modules.clients.agents.agent_server import agent_app as maydan_app

# Создаем основное приложение
app = FastAPI()

# Подключаем агентов с разными префиксами
app.mount("/a2a/foryouflowers", foryouflowers_app)
app.mount("/a2a/maydan", foryouflowers_app)

# app.include_router(foryouflowers_app, prefix="/a2a/foryouflowers")
# app.mount("/a2a/foryouflowers/.well-known", StaticFiles(directory="src/modules/bots/AI_Consultant/a2a/.well-known"), name="foryouflowers_well_known")

# app.include_router(maydan_app, prefix="/a2a/maydan")
# app.mount("/a2a/maydan/.well-known", StaticFiles(directory="src/modules/clients/agents/.well-known"), name="maydan_well_known")

# Запускаем приложение
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)