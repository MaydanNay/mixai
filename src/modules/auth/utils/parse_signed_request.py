import json
import hmac
import base64
import hashlib
import logging
from fastapi import HTTPException

def parse_signed_request(signed_request: str, secret: str) -> dict:
    """Разбираем signed_request от Instagram."""
    try:
        sig_encoded, payload_encoded = signed_request.split('.', 1)

        # Восстанавливаем Base64 paddings
        sig = base64.urlsafe_b64decode(sig_encoded + '=' * (-len(sig_encoded) % 4))
        payload = base64.urlsafe_b64decode(payload_encoded + '=' * (-len(payload_encoded) % 4))
        data = json.loads(payload)
    
        # Проверяем HMAC-SHA256
        expected = hmac.new(secret.encode(), payload_encoded.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expected):
            raise HTTPException(status_code=400, detail="Invalid signed_request")
        return data
    except Exception as e:
        logging.error(f"Error parsing signed_request: {e}")
        raise HTTPException(status_code=400, detail="Invalid signed_request")