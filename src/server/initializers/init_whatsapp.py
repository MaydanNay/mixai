import os
import time
import httpx
import asyncio
import logging
from typing import List

WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
WHA_PORT = os.getenv("WHA_PORT", "8070")
WHA_BASE = f"http://{WHA_HOST}:{WHA_PORT}/wa"

# Параметры (можно переопределить через env)
PARALLEL_LIMIT = int(os.getenv("WA_INIT_PARALLEL", "6"))
STATUS_TIMEOUT = float(os.getenv("WA_STATUS_TIMEOUT", "3.0"))
INIT_RETRIES = int(os.getenv("WA_INIT_RETRIES", "3"))
INIT_POLL_MAX = float(os.getenv("WA_INIT_POLL_MAX", "12.0"))
POLL_BASE = float(os.getenv("WA_INIT_POLL_BASE", "0.5"))

# Поддержка таймаутов httpx
HTTP_TIMEOUT = float(os.getenv("WA_HTTP_TIMEOUT", "10.0"))

# ждём пока WhatsApp HTTP поднимется и ответит на /wa/status/<probe>
WA_WAIT_TIMEOUT = float(os.getenv("WA_WAIT_TIMEOUT", "20.0"))
WA_WAIT_POLL = float(os.getenv("WA_WAIT_POLL", "0.5"))


async def wait_whatsapp_service(timeout: float | None = None) -> bool:
    timeout = timeout if timeout is not None else WA_WAIT_TIMEOUT
    start = time.time()
    probe_id = "healthprobe"
    url = f"{WHA_BASE}/status/{probe_id}"
    async with httpx.AsyncClient() as client:
        while time.time() - start < timeout:
            try:
                r = await client.get(url, timeout=1.5)
                if r.status_code < 500:
                    return True
            except Exception:
                pass
            await asyncio.sleep(WA_WAIT_POLL)
    return False


async def _check_status(client: httpx.AsyncClient, user_id: str) -> bool:
    """Проверить /wa/status/{user_id}
    вернуть True если ready/authenticated/uiReady"""
    url = f"{WHA_BASE}/status/{user_id}"
    try:
        r = await client.get(url, timeout=STATUS_TIMEOUT)
        if r.status_code == 200:
            try:
                payload = r.json()
                if payload.get("ready") or payload.get("authenticated") or payload.get("uiReady"):
                    return True
            except Exception:
                txt = (r.text or "").lower()
                return ("ready" in txt) or ("authenticated" in txt) or ("uiready" in txt)
        return False
    except Exception as e:
        logging.debug("[wa-init] status check failed for %s: %s", user_id, e)
        return False


async def _post_init(client: httpx.AsyncClient, user_id: str) -> httpx.Response | None:
    url = f"{WHA_BASE}/init/{user_id}"
    for attempt in range(1, INIT_RETRIES + 1):
        try:
            r = await client.post(url, timeout=HTTP_TIMEOUT)
            return r
        except Exception as e:
            logging.warning("[wa-init] POST init failed for %s attempt=%s: %s", user_id, attempt, e)
            if attempt < INIT_RETRIES:
                await asyncio.sleep(0.5 * attempt)
    return None


async def _ensure_one(client: httpx.AsyncClient, business_id: str, db_conn=None) -> bool:
    """Убедиться, что клиент для business_id инициализирован. 
    Возвращает True при успехе
    """
    candidates = [str(business_id), f"RemoteAuth-{business_id}"]

    # 1. Если уже готов — не трогаем
    for user_id in candidates:
        if await _check_status(client, user_id):
            logging.info("[wa-init] already ready user=%s (business=%s)", user_id, business_id)
            if db_conn is not None:
                try:
                    await db_conn.execute_query("""
                        UPDATE services.whatsapp 
                            SET whatsapp_last_init = NOW() 
                        WHERE business_id = $1
                    """, params=(business_id,), fetch=False)
                except Exception:
                    logging.debug("[wa-init] couldn't update whatsapp_last_init for %s", business_id)
            return True

    # 2. Попробуем инициализировать — пробуем оба варианта userId
    for user_id in candidates:
        logging.info("[wa-init] trying init for user=%s (business=%s)", user_id, business_id)
        resp = await _post_init(client, user_id)
        if resp is None:
            logging.warning("[wa-init] init request failed (no response) for user=%s", user_id)
            continue
        if resp.status_code >= 400:
            logging.warning("[wa-init] init returned %s for user=%s: %s", resp.status_code, user_id, (resp.text or "")[:200])

        elapsed = 0.0
        backoff = POLL_BASE
        while elapsed < INIT_POLL_MAX:
            if await _check_status(client, user_id):
                logging.info("[wa-init] user=%s became ready after %.2fs (business=%s)", user_id, elapsed, business_id)
                if db_conn is not None:
                    try:
                        await db_conn.execute_query(
                            "UPDATE services.whatsapp SET whatsapp_last_init = NOW() WHERE business_id = $1",
                            params=(business_id,), fetch=False
                        )
                    except Exception:
                        logging.debug("[wa-init] couldn't update whatsapp_last_init for %s", business_id)
                return True
            await asyncio.sleep(backoff + (0.05 * (0.5 - os.urandom(1)[0] / 255.0)))  # небольшая случайность
            elapsed += backoff
            backoff = min(backoff * 1.8, 2.0)
        logging.warning("[wa-init] timeout waiting for user=%s to become ready (business=%s)", user_id, business_id)

    logging.warning("[wa-init] all attempts exhausted for business=%s", business_id)
    return False



async def init_wa_sessions(db_conn, business_ids: list | None = None):
    """Инициализировать все сессии.
       Если business_ids переданы — инициализирует только их, иначе считывает из БД."""
    # дождаться готовности WhatsApp сервиса (без фатала)
    try:
        ready = await wait_whatsapp_service()
        if not ready:
            logging.warning("[wa-init] whatsapp service did not respond within wait timeout; proceeding anyway")
    except Exception as e:
        logging.debug("[wa-init] wait_whatsapp_service error: %s", e)

    try:
        if business_ids is None:
            rows = await db_conn.execute_query("""
                SELECT business_id 
                FROM services.whatsapp
                WHERE (session_data IS NOT NULL OR session_zip IS NOT NULL)
            """, fetch=True)
            business_ids = [r["business_id"] for r in rows if r.get("business_id")]
    except Exception as e:
        logging.exception("[wa-init] failed to query whatsapp sessions: %s", e)
        return

    if not business_ids:
        logging.info("[wa-init] no whatsapp sessions found to init")
        return

    logging.info("[wa-init] will init %s whatsapp sessions (parallel=%s)", len(business_ids), PARALLEL_LIMIT)

    sem = asyncio.Semaphore(PARALLEL_LIMIT)
    async with httpx.AsyncClient() as client:
        async def worker(bid):
            async with sem:
                try:
                    ok = await _ensure_one(client, bid, db_conn=db_conn)
                    logging.info("[wa-init] result for %s -> %s", bid, ok)
                    return ok
                except Exception as e:
                    logging.exception("[wa-init] unexpected error for %s: %s", bid, e)
                    return False

        tasks = [asyncio.create_task(worker(bid)) for bid in business_ids]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        success = sum(1 for r in results if r is True)
        logging.info("[wa-init] finished: %s/%s succeeded", success, len(business_ids))
