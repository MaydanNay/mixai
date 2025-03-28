# Берем готовую "коробку" с Python
FROM python:3.13.2

# Создаем папку внутри коробки
WORKDIR /app

# Копируем список зависимостей (requirements.txt) и устанавливаем их
COPY requirements.txt .
RUN pip install -r requirements.txt

# Копируем все файлы проекта
COPY . .

# Говорим, как запускать приложение
CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8080"]