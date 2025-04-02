import httpx
import logging

async def fetch_instagram_profile(access_token: str, user_id: str) -> dict:
    """
    Получает информацию о профиле пользователя Instagram по идентификатору пользователя.
    """
    url = f"https://graph.instagram.com/v22.0/{user_id}"
    params = {
        "fields": "name,username,profile_pic,follower_count,is_user_follow_business,is_business_follow_user",
        "access_token": access_token
    }
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
        if response.status_code == 200:
            profile_data = response.json()
            logging.info(f"Получена информация о профиле пользователя {user_id}: {profile_data}")
            return profile_data
        else:
            logging.error(f"Ошибка получения профиля для {user_id}: {response.status_code} {response.text}")
            return {}
    except Exception as e:
        logging.error(f"Исключение при получении профиля пользователя {user_id}: {e}")
        return {}