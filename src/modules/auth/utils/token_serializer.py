import os
import secrets
from itsdangerous import URLSafeTimedSerializer

secret_key = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(64)
serializer = URLSafeTimedSerializer(secret_key)