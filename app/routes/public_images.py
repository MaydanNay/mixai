import logging
import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

def images(app: FastAPI):
    
    # Определяем пути к директориям с изображениями
    IMAGE_FOLDERS = {
        'user_images': os.path.join(os.getcwd(), 'user_images'),
        'bouquets_recipes_images': os.path.join(os.getcwd(), 'bouquets_recipes_images'),
        'bouquets_showcase_images': os.path.join(os.getcwd(), 'bouquets_showcase_images'),
        'items_catalog_images': os.path.join(os.getcwd(), 'items_catalog_images')
    }

    @app.get("/images/{folder}/{file_name:path}")
    async def serve_image(folder: str, file_name: str):
        if folder not in IMAGE_FOLDERS:
            raise HTTPException(status_code=404, detail="Неверная категория изображений")
        directory = IMAGE_FOLDERS[folder]
        file_path = os.path.join(directory, file_name)
        if not os.path.exists(file_path):
            logging.error(f"Файл не найден: {file_path}")
            raise HTTPException(status_code=404, detail="Файл не найден")
        try:
            return FileResponse(file_path)
        except Exception as e:
            logging.error(f"Ошибка при отправке файла: {e}")
            raise HTTPException(status_code=404, detail=str(e))






# import logging
# import os
# from flask import jsonify, send_from_directory

# def images(app):
#     # Определяем пути к директориям с изображениями
#     IMAGE_FOLDERS = {
#         'user_images': os.path.join(os.getcwd(), 'user_images'),
#         'bouquets_recipes_images': os.path.join(os.getcwd(), 'bouquets_recipes_images'),
#         'bouquets_showcase_images': os.path.join(os.getcwd(), 'bouquets_showcase_images'),
#         'items_catalog_images': os.path.join(os.getcwd(), 'items_catalog_images')
#     }

#     @app.route('/images/<folder>/<path:file_name>', methods=['GET'])
#     def serve_image(folder, file_name):
#         if folder in IMAGE_FOLDERS:
#             directory = IMAGE_FOLDERS[folder]
#             try:
#                 return send_from_directory(directory, file_name)
#             except Exception as e:
#                 logging.error(f"Ошибка при отправке файла: {e}")
#                 return jsonify({"status": "error", "message": str(e)}), 404
#         else:
#             return jsonify({"status": "error", "message": "Неверная категория изображений"}), 404
