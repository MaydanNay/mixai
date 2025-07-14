import hmac
import hashlib
import requests

# Входные параметры
ACCESS_TOKEN = "EAAOID8ZBfnYUBPJ9RxbZBCVZCFeoyWgbMQmgzfe2QkaKcNF6vAcvbfUEe5PStZAZCodOLGTDMV31JqhQZAKdGvjGmtEafBEzPRZBpNOM1pEXHRvN4zL3Y9t0ZAAUBtZAoW7Uyv1zCOfZALk3sS3eNC0zURO8LzrBHJh9FoUDoBlnRWiAAEyowpjYz1XFhhNh1VsXPbHjOlC3IFH5a0"
APP_SECRET = "9f5b681dc38f0e0c3aff7c803696954c"
BUSINESS_APP = "994026419363205"
SYSTEM_USER = "122121963164828805"
SCOPE = "business_management,ads_management"

def get_appsecret_proof(token: str, secret: str) -> str:
    """Вычисляет HMAC‑SHA256 от access_token с вашим app_secret.
    """
    digest = hmac.new(
        key=secret.encode('utf-8'),
        msg=token.encode('utf-8'),
        digestmod=hashlib.sha256
    ).hexdigest()
    print(f"Computed appsecret_proof: {digest}")
    return digest

def refresh_system_user_token():
    proof = get_appsecret_proof(ACCESS_TOKEN, APP_SECRET)
    url = f"https://graph.facebook.com/v22.0/{SYSTEM_USER}/access_tokens"
    params = {
        "access_token": ACCESS_TOKEN,
        "business_app": BUSINESS_APP,
        "scope": SCOPE,
        "appsecret_proof": proof
    }

    print("Sending POST request to Graph API...")
    response = requests.post(url, data=params)
    print(f"HTTP {response.status_code}")
    try:
        data = response.json()
        print("Response JSON:")
        print(data)
    except ValueError:
        print("Non-JSON response:")
        print(response.text)

if __name__ == "__main__":
    refresh_system_user_token()
