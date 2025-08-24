import os
import httpx
import logging
from asyncio import gather

WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
WHA_PORT = os.getenv("WHA_PORT", "8070")
WHA_BASE_URL = f"http://{WHA_HOST}:{WHA_PORT}/wa"

async def init_wa_sessions(db_conn):
    try:
        rows = await db_conn.execute_query("""
            SELECT business_id FROM services.whatsapp
            WHERE session_data IS NOT NULL
        """, fetch=True)
        if not rows:
            return
        async with httpx.AsyncClient(timeout=10.0) as client:
            tasks = []
            for r in rows:
                bid = r.get('business_id')
                if not bid:
                    continue
                url = f"{WHA_BASE_URL}/wa/init/{bid}"
                tasks.append(client.post(url))

            # Параллельно, но с обработкой ошибок
            results = await gather(*tasks, return_exceptions=True)
            for res in results:
                if isinstance(res, Exception):
                    logging.warning("WA init call failed", exc_info=res)
                else:
                    if res.status_code != 200:
                        logging.warning("WA init returned %s %s", res.status_code, res.text)
    except Exception:
        logging.exception("init_wa_sessions failed")