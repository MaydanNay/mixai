# 1) Базовый образ с конкретной версией
FROM python:3.14-slim-bullseye

# 2) Рабочая папка
WORKDIR /app

# 3) Копируем зависимости
COPY requirements.txt constraints.txt ./

# 4) Устанавливаем пакеты
RUN pip install --no-cache-dir \
      -r requirements.txt \
      -c constraints.txt

# 5) Копируем исходники приложения
COPY . .

# 6) Запуск приложения
CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8080"]
