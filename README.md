# mixai
Python 3.13.2

Команда запуска:
uvicorn src.app:app --host 0.0.0.0 --port 8080

# Docker
docker-compose -f docker/docker-compose.yml down
docker-compose -f docker/docker-compose.yml up --build -d
docker-compose -f docker/docker-compose.yml logs -f app

# GitHub
git add .
git commit -m "m"
git push -u origin main

# Сервер
git pull origin main
pm2 restart 0
pm2 logs 0