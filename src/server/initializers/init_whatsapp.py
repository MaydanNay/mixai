# import asyncio
# import os
# import httpx
# import logging
# from asyncio import gather

# WHA_HOST = os.getenv("WHA_HOST", "whatsapp")
# WHA_PORT = os.getenv("WHA_PORT", "8070")
# WHA_BASE_URL = f"http://{WHA_HOST}:{WHA_PORT}/wa"

# async def init_wa_sessions(db_conn):
#     try:
#         rows = await db_conn.execute_query("""
#             SELECT business_id FROM services.whatsapp
#             WHERE session_data IS NOT NULL
#         """, fetch=True)
#         if not rows:
#             return
#         async with httpx.AsyncClient(timeout=10.0) as client:
#             tasks = []

#             async def _post_with_retries(url, max_retries=5, delay=1.0):
#                 for attempt in range(1, max_retries + 1):
#                     try:
#                         resp = await client.post(url, timeout=10.0)
#                         return resp
#                     except Exception as e:
#                         logging.warning("WA init POST failed (attempt %s/%s) %s -> %s", attempt, max_retries, url, str(e))
#                         if attempt < max_retries:
#                             await asyncio.sleep(delay * attempt)
#                 return None

#             for r in rows:
#                 bid = r.get('business_id')
#                 if not bid:
#                     continue
#                 url = f"{WHA_BASE_URL}/init/{bid}"
#                 tasks.append(_post_with_retries(url))

#             # Параллельно, но с обработкой ошибок
#             results = await gather(*tasks, return_exceptions=True)
#             for res in results:
#                 if isinstance(res, Exception) or res is None:
#                     logging.warning("WA init call failed (all retries) or returned exception.")
#                 else:
#                     if res.status_code != 200:
#                         logging.warning("WA init returned %s %s", res.status_code, res.text)
#     except Exception:
#         logging.exception("init_wa_sessions failed")