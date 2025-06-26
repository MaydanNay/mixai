import os
import hmac
import hashlib

def verify_signature(raw_body: bytes, sig_header: str, META_APP_SECRET: os) -> bool:
    """Проверяет HMAC-SHA256 подпись"""
    if not sig_header:
        return False
    received = sig_header.split("=", 1)[-1]
    expected = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, expected)