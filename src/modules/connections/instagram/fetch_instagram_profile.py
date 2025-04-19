import json
import logging

from src.server.http_client import fetch_with_retry

# Получает информацию о профиле пользователя Instagram по идентификатору пользователя
async def fetch_instagram_profile(access_token: str, user_id: str) -> dict:
    url = f"https://graph.instagram.com/v22.0/{user_id}"
    params = {
        "fields": "name,username,profile_pic,follower_count,is_user_follow_business,is_business_follow_user",
        "access_token": access_token
    }
    try:
        profile_data = await fetch_with_retry(url, params)
        # logging.info(f"Получена информация о профиле пользователя {user_id}: {json.dumps(profile_data, indent=4, ensure_ascii=False)}")
        return profile_data
    except Exception as e:
        logging.error(f"Не удалось получить профиль {user_id}: {e}")
        return None
    

async def get_instagram_profile(access_token: str, user_id: str):
    url = f"https://graph.instagram.com/v22.0/{user_id}"
    params = {
        "fields": "id,username,account_type,media_count",
        "access_token": access_token
    }
    try:
        profile_data = await fetch_with_retry(url, params)
        # logging.info(f"Информация о профиле: {profile_data}")
        return profile_data
    except Exception as e:
        logging.error(f"Не удалось получить базовый профиль {user_id}: {e}")
        return None


# Функция для получения списка публикаций пользователя Instagram 
async def get_instagram_media(user_id: str, access_token: str):
    url = f"https://graph.instagram.com/{user_id}/media"
    params = {
        "fields": "id,caption,media_type,media_url,permalink,timestamp",
        "access_token": access_token
    }
    try:
        media_data = await fetch_with_retry(url, params)
        # logging.info(f"Список публикаций: {json.dumps(media_data, indent=4, ensure_ascii=False)}")
        return media_data
    except Exception as e:
        logging.error(f"Не удалось получить медиа {user_id}: {e}")
        return None
    



# # Получает информацию о профиле пользователя Instagram по идентификатору пользователя
# async def fetch_instagram_profile(access_token: str, user_id: str) -> dict:
#     url = f"https://graph.instagram.com/v22.0/{user_id}"
#     params = {
#         "fields": "name,username,profile_pic,follower_count,is_user_follow_business,is_business_follow_user",
#         "access_token": access_token
#     }
#     try:
#         response = await client.get(url, params=params)
#         if response.status_code == 200:
#             profile_data = response.json()
#             # logging.info(f"Получена информация о профиле пользователя {user_id}: {json.dumps(profile_data, indent=4, ensure_ascii=False)}")

#             return profile_data
#         else:
#             logging.error(f"Ошибка получения профиля для {user_id}: {response.status_code} {response.text}")
#             return {}
#     except Exception as e:
#         logging.error(f"Исключение при получении профиля пользователя {user_id}: {e}")
#         return {}


# # Функция для получения информации о профиле пользователя Instagram
# async def get_instagram_profile(access_token: str, user_id: str):
#     url = f"https://graph.instagram.com/{user_id}"
#     params = {
#         "fields": "id,username,account_type,media_count",
#         "access_token": access_token
#     }
#     response = await client.get(url, params=params)
#     if response.raise_for_status() == 200:
#         profile_data = response.json()
#         # logging.info(f"Информация о профиле: {profile_data}")
#         return profile_data
#     else:
#         logging.error(f"Ошибка получения информации о профиле: {response.text}")
#         return None

# # Функция для получения списка публикаций пользователя Instagram 
# async def get_instagram_media(user_id: str, access_token: str):
#     url = f"https://graph.instagram.com/{user_id}/media"
#     params = {
#         "fields": "id,caption,media_type,media_url,permalink,timestamp",
#         "access_token": access_token
#     }
#     response = await client.get(url, params=params)
#     if response.status_code == 200:
#         media_data = response.json()
#         logging.info(f"Список публикаций: {json.dumps(media_data, indent=4, ensure_ascii=False)}")
#         return media_data
#     else:
#         logging.error(f"Ошибка получения публикаций: {response.text}")
#         return None