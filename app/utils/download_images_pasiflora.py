import os
import re
import requests
import logging
from io import BytesIO
from PIL import Image
from unidecode import unidecode

url_images = os.getenv('URL_IMAGES')

def sanitize_filename_component(component: str) -> str:
    """
    Очищает компонент имени файла:
    - преобразует кириллицу в латиницу,
    - заменяет символы перевода строки на подчеркивание,
    - заменяет пробелы на тире,
    - удаляет недопустимые символы: \ / * ? : " < > |
    """
    # Преобразуем кириллицу в латиницу
    component = unidecode(component)
    component = re.sub(r'[\n\r]+', '_', component)
    component = re.sub(r'\s+', '-', component)
    component = re.sub(r'[\\/*?:"<>|]', '', component)
    return component

def download_images_combined(image_list, save_folder, headers=None, start_index=1):
    if headers is None:
        headers = {}

    # Создаем основную директорию, если она отсутствует
    if not os.path.exists(save_folder):
        os.makedirs(save_folder, exist_ok=True)

    public_urls = []

    for idx, (image_id, bouquet_id, title, image_type, image_url) in enumerate(image_list, start=start_index):
        # Формируем имя файла: очищаем title и добавляем bouquet_id и image_id
        sanitized_title = sanitize_filename_component(title)
        file_name = f"{sanitized_title}_{bouquet_id}_{image_id}.jpg"
        image_path = os.path.join(save_folder, file_name)
        
        # Создаем вложенные директории, если они не существуют
        directory = os.path.dirname(image_path)
        if not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        
        # Если файл уже существует, формируем публичный URL и переходим к следующему изображению
        if os.path.exists(image_path):
            public_url = f"{url_images}/{save_folder}/{file_name}"
            public_urls.append(public_url)
            continue
        
        try:
            response = requests.get(image_url, headers=headers, stream=True)
            if response.status_code == 200:
                content_io = BytesIO(response.content)
                image = Image.open(content_io)
                image = image.convert("RGB")
                image.save(image_path, format="JPEG")
                
                public_url = f"{url_images}/{save_folder}/{file_name}"
                logging.info(
                    f"Изображение скачано\n"
                    f"{idx}) {image_type}\n"
                    f"Название: {title}\n"
                    f"ID: {bouquet_id}\n"
                    f"Скачано: {public_url}\n"
                    f"-----"
                )
                public_urls.append(public_url)
            else:
                logging.error(f"Ошибка загрузки {image_url}: {response.status_code} - {response.text}")
        except Exception as e:
            logging.error(f"Ошибка при скачивании {image_url}: {e}")
    
    return public_urls