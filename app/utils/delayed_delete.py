import logging 
import os
import threading

# Время задержки перед удалением
DELETION_DELAY = 24 * 60 * 60

# Функция для удаления изображения
def delayed_delete(file_path, delay=DELETION_DELAY):
    def delete_file():
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logging.info(f"Файл {file_path} успешно удалён с задержкой.")
                
        except Exception as e:
            logging.error(f"Ошибка при удалении файла {file_path}: {e}")
    
    # Запускаем удаление в отдельном потоке с задержкой в 24 часа
    threading.Timer(delay, delete_file).start()