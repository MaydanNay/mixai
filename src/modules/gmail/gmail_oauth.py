# src/modules/gmail/gmail_oauth.py

import os
import json
import httpx
import logging
import secrets
import asyncio
from urllib.parse import urlencode
from datetime import datetime, timedelta, timezone
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse, HTMLResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_optional_entity

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "http://localhost:8080/oauth2/gmail/callback")
REFRESH_BUFFER_SECONDS = 120
_refresh_locks: dict[str, asyncio.Lock] = {}

FERNET_KEY = os.environ.get("ENCRYPTION_KEY")
if not FERNET_KEY:
    raise RuntimeError("FERNET_KEY is not set")
fernet = Fernet(FERNET_KEY)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
    # "https://www.googleapis.com/auth/gmail.compose",
    # "https://www.googleapis.com/auth/gmail.metadata",  # быстрые метаданные, без тел
]


async def ensure_valid_gmail_access_token(user_identifier: str) -> str:
    """Возвращает действующий access_token если он есть и не просрочен.
    НЕ делает refresh. Если токен отсутствует/просрочен — бросает HTTPException 401 с detail 'access_token_expired' или 'gmail_not_connected'.
    """
    rows = await db_conn.execute_query("""
        SELECT id, access_token, refresh_token, token_expires_at
        FROM auth.oauth_accounts
        WHERE user_id = $1 AND provider = 'gmail'
        LIMIT 1
    """, params=(user_identifier,), fetch=True)
    if not rows:
        raise HTTPException(status_code=401, detail="gmail_not_connected")

    rec = rows[0]
    enc_access = rec.get("access_token")
    expires_at = rec.get("token_expires_at")
    now = datetime.now(timezone.utc)

    # нормализация expires_at
    if expires_at:
        if isinstance(expires_at, str):
            try:
                expires_at = datetime.fromisoformat(expires_at)
            except Exception:
                try:
                    expires_at = datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S%z")
                except Exception:
                    expires_at = None
        if isinstance(expires_at, datetime) and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

    if not enc_access or not expires_at or expires_at <= now:
        # токен отсутствует или просрочен — не делаем refresh здесь
        raise HTTPException(status_code=401, detail="access_token_expired")

    try:
        return fernet.decrypt(enc_access.encode()).decode()
    except Exception:
        logging.exception("Failed to decrypt access_token")
        # чтобы клиент инициировал реаутентификацию / refresh точечно
        raise HTTPException(status_code=401, detail="access_token_decrypt_failed")


async def refresh_gmail_access_token(user_identifier: str) -> str:
    """Выполняет refresh используя refresh_token из БД. Возвращает новый access_token (plain).
    Обновляет access_token, token_expires_at и при возможности refresh_token в БД.
    Бросает HTTPException при ошибках (401 -> реаутентификация нужна).
    """
    if not CLIENT_ID or not CLIENT_SECRET:
        logging.error("Google client id/secret not configured")
        raise HTTPException(status_code=500, detail="google_oauth_not_configured")

    rows = await db_conn.execute_query("""
        SELECT id, refresh_token
        FROM auth.oauth_accounts
        WHERE user_id = $1 AND provider = 'gmail'
        LIMIT 1
    """, params=(user_identifier,), fetch=True)
    if not rows:
        raise HTTPException(status_code=401, detail="gmail_not_connected")
    rec = rows[0]

    # локальный lock по пользователю для предотвращения гонок внутри процесса
    lock = _refresh_locks.get(user_identifier)
    if lock is None:
        candidate = asyncio.Lock()
        lock = _refresh_locks.setdefault(user_identifier, candidate)

    try:
        async with lock:
            # перечитать refresh_token на случай, если он обновился
            rows_after = await db_conn.execute_query("""
                SELECT refresh_token, access_token, token_expires_at
                FROM auth.oauth_accounts
                WHERE id = $1
                LIMIT 1
            """, params=(rec["id"],), fetch=True)
            if rows_after:
                rec = {**rec, **rows_after[0]}

            if not rec.get("refresh_token"):
                raise HTTPException(status_code=401, detail="no_refresh_token;reauth_required")

            try:
                refresh_token = fernet.decrypt(rec["refresh_token"].encode()).decode()
            except InvalidToken:
                logging.exception("InvalidToken when decrypting refresh_token for id=%s", rec["id"])
                await db_conn.execute_query("""
                    UPDATE auth.oauth_accounts
                    SET access_token = NULL, refresh_token = NULL, token_expires_at = NULL, updated_at = now()
                    WHERE id = $1
                """, params=(rec["id"],))
                raise HTTPException(status_code=401, detail="decrypt_refresh_failed;reauth_required")
            except Exception:
                logging.exception("Failed to decrypt refresh token for id=%s", rec["id"])
                raise HTTPException(status_code=500, detail="decrypt_refresh_failed")

            last_exc = None
            resp = None
            for attempt in range(3):
                try:
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        resp = await client.post(
                            GOOGLE_TOKEN_URL,
                            data={
                                "client_id": CLIENT_ID,
                                "client_secret": CLIENT_SECRET,
                                "refresh_token": refresh_token,
                                "grant_type": "refresh_token",
                            },
                            headers={"Accept": "application/json"},
                        )
                    break
                except Exception as e:
                    last_exc = e
                    await asyncio.sleep(0.5 * (2 ** attempt))
            else:
                logging.exception("HTTP error while refreshing token: %s", last_exc)
                raise HTTPException(status_code=502, detail="google_token_refresh_http_error")

            try:
                body = resp.json() if resp.text else {}
            except Exception:
                body = {"error": "invalid_response", "text": resp.text}

            if resp.status_code != 200:
                masked = {k: ("<redacted>" if k in ("access_token", "refresh_token") else v) for k, v in (body or {}).items()}
                logging.warning("Google refresh failed status=%s body=%s", resp.status_code, masked)
                if resp.status_code in (400, 401) and body.get("error") in ("invalid_grant", "invalid_request"):
                    await db_conn.execute_query("""
                        UPDATE auth.oauth_accounts
                        SET access_token = NULL, refresh_token = NULL, token_expires_at = NULL, updated_at = now()
                        WHERE id = $1
                    """, params=(rec["id"],))
                    raise HTTPException(status_code=401, detail="refresh_token_invalid;reauth_required")
                raise HTTPException(status_code=502, detail="google_token_refresh_failed")

            new_access = body.get("access_token")
            if not new_access:
                logging.error("Google refresh response missing access_token: %s", {k: ("<redacted>" if k in ("access_token","refresh_token") else v) for k,v in (body or {}).items()})
                raise HTTPException(status_code=502, detail="no_access_token_from_refresh")

            new_refresh = body.get("refresh_token")  # может быть None
            expires_in = int(body.get("expires_in", 3600))
            expires_at_new = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            try:
                enc_access = fernet.encrypt(new_access.encode()).decode()
                enc_refresh = fernet.encrypt(new_refresh.encode()).decode() if new_refresh else None
            except Exception:
                logging.exception("Failed to encrypt tokens during refresh")
                raise HTTPException(status_code=500, detail="encrypt_failed")

            # Обновляем в БД
            await db_conn.execute_query("""
                UPDATE auth.oauth_accounts
                SET access_token = $1,
                    refresh_token = COALESCE($2, refresh_token),
                    token_expires_at = $3,
                    updated_at = now()
                WHERE id = $4
            """, params=(enc_access, enc_refresh, expires_at_new, rec["id"]))

            return new_access
    finally:
        _refresh_locks.pop(user_identifier, None)



async def gmail_request(user_identifier: str, method: str, url: str, **kwargs):
    """Универсальная обёртка для вызовов Gmail API.
    method: "get"/"post"/"patch"/"delete"
    kwargs: передаются в httpx.AsyncClient.request (json, params, data, headers и т.д.)
    """
    try:
        token = await ensure_valid_gmail_access_token(user_identifier)
    except HTTPException as e:
        if getattr(e, "detail", "") == "access_token_expired":
            token = await refresh_gmail_access_token(user_identifier)
        else:
            raise
    
    headers = kwargs.pop("headers", {}) or {}
    headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.request(
            method, 
            url, 
            headers=headers, 
            **kwargs
        )

    # Если access_token устарел - обновляем
    if resp.status_code == 401:
        try:
            token = await refresh_gmail_access_token(user_identifier)
        except Exception:
            return resp
        headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.request(method, url, headers=headers, **kwargs)

    return resp

def build_auth_url(state: str | None = None):
    scope = " ".join(SCOPES)
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": scope,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
    }
    if state:
        params["state"] = state
    qs = urlencode(params)
    return f"{GOOGLE_AUTH_URL}?{qs}"



def gmail_google(google_router: APIRouter):
    @google_router.get("/oauth2/gmail/start")
    async def gmail_start(request: Request, current_user: dict = Depends(get_optional_entity)):
        if current_user is None:
            raise HTTPException(status_code=401, detail="authentication_required")

        if not CLIENT_ID or not CLIENT_SECRET:
            logging.error("GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET are not configured")
            raise HTTPException(status_code=500, detail="google_oauth_not_configured")

        # secure state for CSRF protection
        state = secrets.token_urlsafe(16)
        try:
            request.session['gmail_oauth_state'] = state
        except Exception:
            # если сессий нет - можно сохранить в БД
            logging.debug("Session not available; consider persisting state in DB for CSRF protection")

        url = build_auth_url(state)
        logging.info("Redirecting to Google OAuth URL: %s", url)
        return RedirectResponse(url)


    @google_router.get("/oauth2/gmail/callback")
    async def gmail_callback(
        code: str | None = None, 
        state: str | None = None, 
        request: Request = None, 
        current_user: dict = Depends(get_optional_entity)
    ):
        if current_user is None:
            raise HTTPException(status_code=401, detail="authentication_required")
        if not code:
            raise HTTPException(status_code=400, detail="missing_code")

        try:
            saved_state = request.session.get('gmail_oauth_state')
            if 'gmail_oauth_state' in request.session:
                del request.session['gmail_oauth_state']
        except Exception:
            saved_state = None

        if saved_state:
            if not state or state != saved_state:
                logging.warning("Invalid OAuth state (possible CSRF). saved=%s received=%s", saved_state, state)
                raise HTTPException(status_code=400, detail="invalid_state")

        # Exchange code -> tokens
        async with httpx.AsyncClient() as client:
            token_resp = await client.post(
                GOOGLE_TOKEN_URL, 
                data = {
                    "code": code,
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "redirect_uri": REDIRECT_URI,
                    "grant_type": "authorization_code",
                }, 
                headers = { "Accept": "application/json" }
            )
            try:
                token_resp.raise_for_status()
            except httpx.HTTPStatusError:
                logging.error("Token exchange failed: status=%s body=%s", token_resp.status_code, token_resp.text)
                raise HTTPException(status_code=400, detail="token_exchange_failed")
            token_data = token_resp.json()

        if "error" in token_data:
            logging.error("Token response error: %s", token_data)
            raise HTTPException(status_code=400, detail=token_data)

        if "access_token" not in token_data:
            logging.error("Token response missing access_token: %s", token_data)
            raise HTTPException(status_code=400, detail="no_access_token")

        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")
        expires_in = int(token_data.get("expires_in", 3600))
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        scopes = token_data.get("scope", " ".join(SCOPES))

        # Получаем gmail пользователя
        async with httpx.AsyncClient() as client:
            profile_resp = await client.get(
                url = "https://gmail.googleapis.com/gmail/v1/users/me/profile", 
                headers = { "Authorization": f"Bearer {access_token}" }
            )
            try:
                profile_resp.raise_for_status()
            except httpx.HTTPStatusError as e:
                logging.error("Failed to fetch Gmail profile: %s %s", profile_resp.status_code, profile_resp.text)
                raise HTTPException(status_code=502, detail="failed_fetch_gmail_profile") from e

        profile_json = profile_resp.json()
        user_email = profile_json.get("emailAddress")
        if not user_email:
            logging.error("Gmail profile missing emailAddress: %s", profile_json)
            raise HTTPException(status_code=502, detail="gmail_profile_no_email")
        
        try:
            enc_access = fernet.encrypt(access_token.encode()).decode()
            enc_refresh = fernet.encrypt(refresh_token.encode()).decode() if refresh_token else None
        except Exception as e:
            logging.exception("Failed to encrypt tokens: %s", e)
            raise HTTPException(status_code=500, detail="encrypt_failed")

        user_identifier = None
        if current_user.get("business_id"):
            user_identifier = str(current_user.get("business_id"))
        elif current_user.get("user_id"):
            user_identifier = str(current_user.get("user_id"))

        # Сохраняем / обновляем в БД
        await db_conn.execute_query("""
            INSERT INTO auth.oauth_accounts (
                user_id, provider, provider_user_id, access_token, refresh_token, 
                token_expires_at, scopes, meta, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, now(), now())
            ON CONFLICT (user_id, provider, provider_user_id)
            DO UPDATE 
                SET access_token = EXCLUDED.access_token,
                    refresh_token = COALESCE(EXCLUDED.refresh_token, oauth_accounts.refresh_token),
                    token_expires_at = EXCLUDED.token_expires_at,
                    scopes = EXCLUDED.scopes,
                    updated_at = now()
        """, params=(user_identifier, "gmail", user_email, enc_access, enc_refresh, 
            expires_at, scopes, json.dumps({"email": user_email}, ensure_ascii=False)))

        html = f"""
            <!doctype html>
            <html>
            <body>
                <script>
                    (function() {{
                        try {{
                            const payload = {{ gmail_connected: true, email: {json.dumps(user_email)}, state: {json.dumps(state)} }};
                            const target = (window.opener && window.opener.location && window.opener.location.origin) ? window.opener.location.origin : window.location.origin;
                            if (window.opener && typeof window.opener.postMessage === 'function') {{
                                window.opener.postMessage(payload, target);
                            }}
                        }} catch(e) {{}}
                        setTimeout(()=> {{
                            try {{ window.close(); }} catch(e){{}}
                        }}, 700);
                    }})();
                </script>
                <div>Готово, теперь можете закрыть это окно</div>
            </body>
            </html>
        """
        return HTMLResponse(html)



    @google_router.post("/oauth2/gmail/disconnect")
    async def gmail_disconnect(
        request: Request, 
        current_user: dict = Depends(get_optional_entity)
    ):
        if current_user is None:
            raise HTTPException(status_code=401)
        
        business_id = current_user.get("business_id") or current_user.get("user_id")
        row = await db_conn.execute_query("""
            SELECT id, access_token, refresh_token 
            FROM auth.oauth_accounts 
            WHERE user_id = $1 AND provider = 'gmail' 
            LIMIT 1
        """, params=(business_id,), fetch=True)
        if not row:
            return JSONResponse({"ok": True})
        
        r = row[0]

        # try revoke both tokens
        try:
            if r.get("refresh_token"):
                token = fernet.decrypt(r["refresh_token"].encode()).decode()
                async with httpx.AsyncClient() as client:
                    await client.post("https://oauth2.googleapis.com/revoke", data={"token": token})
        except Exception:
            logging.exception("Failed to revoke token (ignoring)")

        await db_conn.execute_query("""
            DELETE FROM auth.oauth_accounts 
            WHERE id = $1
        """, params=(r["id"],))
        return JSONResponse({"ok": True})


    @google_router.get("/project/current/gmail/status")
    async def gmail_status(current_user: dict = Depends(get_optional_entity)):
        if current_user is None:
            return JSONResponse({"connected": False})
        
        business_id = current_user.get("business_id") or current_user.get("user_id")
        rows = await db_conn.execute_query("""
            SELECT provider_user_id, token_expires_at 
            FROM auth.oauth_accounts 
            WHERE user_id = $1 AND provider = 'gmail' 
            LIMIT 1
        """, params=(business_id,), fetch=True)
        if not rows:
            return JSONResponse({"connected": False})
        r = rows[0]

        # Сериализуем token_expires_at
        te = r.get("token_expires_at")
        if te is None:
            te_serialized = None
        else:
            try:
                if hasattr(te, "isoformat"):
                    te_serialized = te.isoformat()
                else:
                    te_serialized = str(te)
            except Exception:
                te_serialized = str(te)

        return JSONResponse({
            "connected": True,
            "email": r.get("provider_user_id"),
            "token_expires_at": te_serialized
        })
