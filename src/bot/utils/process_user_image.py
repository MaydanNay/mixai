import os
import uuid
import logging
import asyncio
import aiohttp
import aiofiles
from io import BytesIO
from PIL import Image

# Время задержки перед удалением (24 часа)
DELETION_DELAY = 24 * 60 * 60

def resize_image(image, scale_factor=1.5):
    """
    Изменяет разрешение изображения.
    """
    try:
        # Получаем текущие размеры
        original_width, original_height = image.size

        # Вычисляем новые размеры, уменьшенные
        new_width = int(original_width / scale_factor)
        new_height = int(original_height / scale_factor)

        # Изменяем размер изображения
        resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        logging.info(f"Изменение разрешения: {original_width}x{original_height} -> {new_width}x{new_height}")
        return resized_image
    except Exception as e:
        logging.error(f"Ошибка изменения разрешения изображения: {e}")
        return image

def compress_image(image, quality=30):
    """
    Сжимает изображение и возвращает BytesIO.
    """
    try:
        compressed_io = BytesIO()
        image.save(compressed_io, format="JPEG", quality=quality)
        compressed_io.seek(0)
        logging.info("Изображение сжато")
        return compressed_io
    except Exception as e:
        logging.error(f"Ошибка сжатия изображения: {e}")
        return None

async def download_image(user_id, image_url, image_type):
    """
    Загружает и обрабатывает изображение по URL.
    """
    if not image_url:
        logging.info(f"Ссылка {image_type} отсутствует.")
        return None
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(image_url) as response:
                if response.status == 200:
                    content = await response.read()
                    image = Image.open(BytesIO(content))
                    if image.mode == 'RGBA':
                        image = image.convert("RGB")
                    logging.info(f"Изображение отправлено на обработку: {image}")
                    
                    # Обработка: изменение размера и сжатие
                    loop = asyncio.get_running_loop()
                    resized_image = await loop.run_in_executor(None, resize_image, image)
                    compressed_image_io = await loop.run_in_executor(None, compress_image, resized_image)

                    if not compressed_image_io:
                        return None

                    # Генерация уникального имени файла
                    file_name = f"{uuid.uuid4().hex}_{image_type}.jpg"
                    logging.info(f"Изображение {image_type} обработано и сохранено как {file_name}")
                    return {"image_io": compressed_image_io, "file_name": file_name}
                else:
                    logging.error(f"Ошибка загрузки изображения {image_type}: {response.status}")
                    return None
    except Exception as e:
        logging.error(f"Ошибка обработки изображения {image_type}: {e}")
        return None

async def process_user_data(user_id, user_image, user_share, user_story):
    """
    Обрабатывает данные пользователя и загружает изображения.
    """
    results = {}
    tasks = []
    
    if user_image:
        tasks.append(asyncio.create_task(download_image(user_id, user_image, "user_image")))
    if user_share:
        tasks.append(asyncio.create_task(download_image(user_id, user_share, "user_share")))
    if user_story:
        tasks.append(asyncio.create_task(download_image(user_id, user_story, "user_story")))
    
    downloaded = await asyncio.gather(*tasks)
    idx = 0
    if user_image:
        results["user_image"] = downloaded[idx]
        idx += 1
    if user_share:
        results["user_share"] = downloaded[idx]
        idx += 1
    if user_story:
        results["user_story"] = downloaded[idx]
        idx += 1

    return results

async def url_image(user_id, user_image, user_share, user_story):
    """
    Конвертирует изображение в JPEG, сжимает его, сохраняет в папку и возвращает публичный URL в виде строки.
    """
    UPLOAD_FOLDER = os.path.join(os.getcwd(), 'images', 'user_images')
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    url_images = os.getenv('URL_IMAGES')
    
    try:
        results = await process_user_data(user_id, user_image, user_share, user_story)
        public_url = None  # переменная для URL
        # Проходим по результатам и берем первый найденный URL
        for value in results.values():
            if value:
                image_io = value["image_io"]
                file_name = value["file_name"]
                save_path = os.path.join(UPLOAD_FOLDER, file_name)

                # Сохранение файла во временную папку
                async with aiofiles.open(save_path, 'wb') as f:
                    await f.write(image_io.getvalue())

                public_url = f"{url_images}/user_images/{file_name}"
                # Удаляем файл через 24 часа
                asyncio.create_task(delayed_delete(save_path))
                break  
        return public_url
    except Exception as e:
        logging.error(f"Ошибка конвертации изображения: {e}")
        return None

async def delayed_delete(file_path, delay=DELETION_DELAY):
    """
    Удаляет изображение пользователя через 24 часа.
    """
    await asyncio.sleep(delay)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logging.info(f"Файл {file_path} успешно удалён с задержкой.")
    except Exception as e:
        logging.error(f"Ошибка при удалении файла {file_path}: {e}")
