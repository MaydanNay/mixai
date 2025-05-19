import os
import httpx
import asyncio
import logging
from fastapi import HTTPException

async def make_api_call(url, method='GET', headers=None, params=None, json=None, retries=3):
    """Универсальная функция для асинхронных вызовов API с повторными попытками.
    """
    async with httpx.AsyncClient() as client:
        for attempt in range(retries):
            try:
                if method == 'GET':
                    response = await client.get(url, headers=headers, params=params, timeout=10)
                elif method == 'POST':
                    response = await client.post(url, headers=headers, json=json, timeout=10)
                else:
                    raise ValueError('Unsupported method')
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logging.error(f"Ошибка API: {e.response.text}")
                if attempt == retries - 1:
                    error_data = e.response.json()
                    error_message = error_data.get('error', {}).get('message', 'Unknown error')
                    raise HTTPException(status_code=e.response.status_code, detail=error_message)
                await asyncio.sleep(1)