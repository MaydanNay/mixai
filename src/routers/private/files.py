import os
import logging
from typing import List
from fastapi.responses import FileResponse
from fastapi import APIRouter, HTTPException

# Маршрут для обработки запросов на получение изображений
def files(router: APIRouter):
    IMAGE_FOLDERS = {
        'user_images': os.path.join(os.getcwd(), '.download', 'images', 'user_images'),
        'bouquets_recipes_images': os.path.join(os.getcwd(), '.download', 'images', 'bouquets_recipes_images'),
        'bouquets_showcase_images': os.path.join(os.getcwd(), '.download', 'images','bouquets_showcase_images'),
        'items_catalog_images': os.path.join(os.getcwd(), '.download', 'images','items_catalog_images'),
        'auto_lider': os.path.join(os.getcwd(), '.download', 'images','auto_lider'),
        'a_fasad_07': os.path.join(os.getcwd(), '.download', 'images','a_fasad_07'),
        'product': os.path.join(os.getcwd(), '.uploads', 'business_profile')
    }

    AUDIO_FOLDERS = {
        'instagram': os.path.join(os.getcwd(), '.download', 'audios', 'instagram'),
        'whatsapp': os.path.join(os.getcwd(), '.download', 'audios', 'whatsapp'),
    }

    # 1) Список категорий
    @router.get("/images", summary="Список категорий изображений")
    async def list_image_categories() -> List[str]:
        return list(IMAGE_FOLDERS.keys())

    # 2) Список файлов в категории
    @router.get("/images/{folder}", summary="Список файлов в категории изображений")
    async def list_images_in_folder(folder: str) -> List[str]:
        if folder not in IMAGE_FOLDERS:
            raise HTTPException(status_code=404, detail="Неверная категория изображений")
        directory = IMAGE_FOLDERS[folder]
        try:
            files = [
                f for f in os.listdir(directory)
                if os.path.isfile(os.path.join(directory, f))
            ]
        except OSError as e:
            logging.error(f"Ошибка чтения директории {directory}: {e}")
            raise HTTPException(status_code=500, detail="Ошибка сервера")
        return files

    # 3) Отдача конкретного файла
    @router.api_route("/images/{folder}/{file_name:path}", methods=["GET", "HEAD"])
    async def images(folder: str, file_name: str):
        if folder not in IMAGE_FOLDERS:
            raise HTTPException(status_code=404, detail="Неверная категория изображений")
        
        directory = IMAGE_FOLDERS[folder]
        file_path = os.path.join(directory, file_name)
        if not os.path.exists(file_path):
            logging.error(f"Файл не найден: {file_path}")
            raise HTTPException(status_code=404, detail="Файл не найден")
        
        try:
            return FileResponse(file_path, media_type="image/jpeg")
        except Exception as e:
            logging.error(f"Ошибка при отправке файла: {e}")
            raise HTTPException(status_code=404, detail=str(e))
        
    # Публикуем изображения из указанных директорий в AUDIO_FOLDERS
    @router.get("/audios/{folder}/{file_name:path}")
    async def audios(folder: str, file_name: str):
        if folder not in AUDIO_FOLDERS:
            raise HTTPException(status_code=404, detail="Неверная категория аудио")
        
        directory = AUDIO_FOLDERS[folder]
        file_path = os.path.join(directory, file_name)
        if not os.path.exists(file_path):
            logging.error(f"Файл не найден: {file_path}")
            raise HTTPException(status_code=404, detail="Файл не найден")
        try:
            return FileResponse(file_path, media_type="audio/mpeg")
        except Exception as e:
            logging.error(f"Ошибка при отправке файла: {e}")
            raise HTTPException(status_code=404, detail=str(e))