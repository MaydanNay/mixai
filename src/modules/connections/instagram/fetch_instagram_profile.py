import json
import httpx
import logging
from fastapi import Depends

from src.server.startup import get_http_client

# Получает информацию о профиле пользователя Instagram по идентификатору пользователя
async def fetch_instagram_profile(access_token: str, user_id: str, client: httpx.AsyncClient = Depends(get_http_client)) -> dict:
    url = f"https://graph.instagram.com/v22.0/{user_id}"
    params = {
        "fields": "name,username,profile_pic,follower_count,is_user_follow_business,is_business_follow_user",
        "access_token": access_token
    }
    try:
        response = await client.get(url, params=params)
        if response.status_code == 200:
            profile_data = response.json()
            # logging.info(f"Получена информация о профиле пользователя {user_id}: {json.dumps(profile_data, indent=4, ensure_ascii=False)}")

            return profile_data
        else:
            logging.error(f"Ошибка получения профиля для {user_id}: {response.status_code} {response.text}")
            return {}
    except Exception as e:
        logging.error(f"Исключение при получении профиля пользователя {user_id}: {e}")
        return {}


# Функция для получения информации о профиле пользователя Instagram
async def get_instagram_profile(access_token: str, user_id: str, client: httpx.AsyncClient = Depends(get_http_client)):
    url = f"https://graph.instagram.com/{user_id}"
    params = {
        "fields": "id,username,account_type,media_count",
        "access_token": access_token
    }
    response = await client.get(url, params=params)
    if response.status_code == 200:
        profile_data = response.json()
        # logging.info(f"Информация о профиле: {profile_data}")
        return profile_data
    else:
        logging.error(f"Ошибка получения информации о профиле: {response.text}")
        return None


# Функция для получения списка публикаций пользователя Instagram 
async def get_instagram_media(user_id: str, access_token: str, client: httpx.AsyncClient = Depends(get_http_client)):
    url = f"https://graph.instagram.com/{user_id}/media"
    params = {
        "fields": "id,caption,media_type,media_url,permalink,timestamp",
        "access_token": access_token
    }
    response = await client.get(url, params=params)
    if response.status_code == 200:
        media_data = response.json()
        logging.info(f"Список публикаций: {json.dumps(media_data, indent=4, ensure_ascii=False)}")
        return media_data
    else:
        logging.error(f"Ошибка получения публикаций: {response.text}")
        return None
    

