from fastapi import FastAPI

from a2a.a2a_foryouflowers.agent_server import agent_app as flowers_app
from a2a.a2a_maydan.agent_server import agent_app as maydan_app

app = FastAPI()

app.mount("/a2a/foryouflowers", flowers_app, name="for-you-flowers")
app.mount("/a2a/maydan", maydan_app, name="maydan")
