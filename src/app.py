import uvicorn
from fastapi import FastAPI
from dotenv import load_dotenv

from config.logging_config import log

from src.startup import startup

# Загрузка переменных окружения
load_dotenv('config/.env', override=True)

# Запускаем логирование и приложение
log.setup()
app = FastAPI(lifespan=startup)

#  /\_/\  
# ( o.o )
#  > ^ <
# -Лютик-

if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8080)