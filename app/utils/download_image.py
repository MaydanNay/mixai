import logging
import requests
from PIL import Image
from io import BytesIO
import uuid
import logging
import os
from dotenv import load_dotenv
from PIL import Image
from io import BytesIO

# Функция для изменения разрешения изображения
def resize_image(image, scale_factor=1.5):
    try:
        # Получаем текущие размеры
        original_width, original_height = image.size

        # Вычисляем новые размеры, уменьшенные
        new_width = int(original_width / scale_factor)
        new_height = int(original_height / scale_factor)

        # Изменяем размер изображения
        resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

        # Логируем весь процесс изменения разрешения
        logging.info(f"Изменение разрешения: {original_width}x{original_height} -> {new_width}x{new_height}")
        return resized_image

    except Exception as e:
        logging.error(f"Ошибка изменения разрешения изображения: {e}")
        return image
    
# Функция для сжатия изображения
def compress_image(image, quality=30):
    try:
        compressed_io = BytesIO()
        image.save(compressed_io, format="JPEG", quality=quality)
        compressed_io.seek(0)
        logging.info(f"Изображение сжато {compressed_io}")
        return compressed_io
    
    except Exception as e:
        logging.error(f"Ошибка сжатия изображения: {e}")
        return None

# Универсальная функция для обработки изображений
def download_image(user_id, image_url, image_type):
    if not image_url:
        logging.info(f"Ссылка {image_type} отсутствует.")
        return None

    try:
        # Загружаем изображение по URL
        response = requests.get(image_url, stream=True)

        if response.status_code == 200:
            image = Image.open(BytesIO(response.content))
            if image.mode == 'RGBA':
                image = image.convert("RGB")
            logging.info(f"Изображение отправляется на сжатие: {image}")

            # Сжимаем изображение
            resized_image = resize_image(image)
            compressed_image_io = compress_image(resized_image)
            if not compressed_image_io:
                return None

            # Генерируем уникальное имя файла
            file_name = f"{uuid.uuid4().hex}_{image_type}.jpg"

            logging.info(f"Изображение {image_type} обработано и сохранено как {file_name}")
            return {"image_io": compressed_image_io, "file_name": file_name}
        else:
            logging.error(f"Ошибка загрузки изображения {image_type}: {response.status_code}")
            return None
        
    except Exception as e:
        logging.error(f"Ошибка обработки изображения {image_type}: {e}")
        return None

# Основная функция для обработки пользовательских данных
def process_user_data(user_id, user_image, user_share, user_story):
    results = {}

    # Обработка user_image
    if user_image:
        results["user_image"] = download_image(user_id, user_image, "user_image")

    # Обработка user_share
    if user_share:
        results["user_share"] = download_image(user_id, user_share, "user_share")

    # Обработка user_story
    if user_story:
        results["user_story"] = download_image(user_id, user_story, "user_story")

    return results

# Функция для конвертации изображения в JPEG, сжимает его и возвращает URL загруженного изображения
def url_image(user_id, user_image, user_share, user_story):

    UPLOAD_FOLDER = os.path.join(os.getcwd(), 'user_images')
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    load_dotenv(".env")
    url_images = os.getenv('URL_IMAGES')

    try:
        results = process_user_data(user_id, user_image, user_share, user_story)
        urls = {}

        for key, value in results.items():
            if value:
                image_io = value["image_io"]
                file_name = value["file_name"]
                save_path = os.path.join(UPLOAD_FOLDER, file_name)

                # Сохранение файла во временную папку
                with open(save_path, 'wb') as f:
                    f.write(image_io.getvalue())

                # Формирование публичного URL
                public_url = f"{url_images}/user_images/{file_name}"
                urls[key] = public_url
                
            return public_url
        return None

    except Exception as e:
        logging.error(f"Ошибка конвертации изображения: {e}")
        return None