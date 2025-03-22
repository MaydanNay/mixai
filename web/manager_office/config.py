import os, secrets
from itsdangerous import URLSafeTimedSerializer

# Получаем секретный ключ из переменных окружения или генерируем один один раз
SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(64)
serializer = URLSafeTimedSerializer(SECRET_KEY)