import logging
import os
import requests
import json
from dotenv import load_dotenv

def connection_data():
    load_dotenv('src/config/.env', override=True)    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
    
    access_token = os.getenv('accessToken')
    if not access_token:
        logging.error("accessToken отсутствует. Убедитесь, что токен задан в .env.")
        exit(1)
    
    BASE_URL = "https://foryouflowersuralsk.posiflora.com/api/v1"
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/vnd.api+json'
    }
    return BASE_URL, headers

def get_bouquets():
    BASE_URL, headers = connection_data()
    store_id = "fc895a17-4c4b-42fc-bfde-bc0159456b2b"
    endpoint = f"filter[stores]={store_id}&filter[statuses]=demonstrated,edited&search=&page[number]=1&page[size]=20&include=store,createdBy,createdBy.worker,images,lines,lines.item&sort=-onWindowAt"
    url = f"{BASE_URL}/bouquets?{endpoint}"
    
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Ошибка запроса: {response.status_code}")
        return None

if __name__ == "__main__":
    data = get_bouquets()
    if data:
        logging.info(f"{json.dumps(data, indent=4, ensure_ascii=False)}")
