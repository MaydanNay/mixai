from fastapi import FastAPI
import uvicorn
from routes.startup import startup

app = FastAPI(lifespan=startup)

if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8080)