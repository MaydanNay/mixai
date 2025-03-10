import logging

def whatsapp_service(data, service):
    try:
        # Инициализация переменных
        user_id = user_name = user_message = user_image = audio_transcription = user_share = user_story = user_video = None

        message = data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {})

        if service == "whatsapp":
            user_id = str(data.get('contact', {}).get('id'))
            user_name = str(data.get('contact', {}).get('username'))
            user_phone = str(data.get('contact', {}).get('phone'))

            # Проверяем текстовое сообщение
            if message.get("text"): 
                user_message = str(message.get('text', {}).get('body'))
                if user_message:
                    print(f"Текстовое сообщение: {user_message}")
                else:
                    logging.info(f"Текстовое сообщение отсутствует")

            # Проверяем изображение
            if message.get("image"): 
                user_image = str(message.get('image', {}).get('url'))
                if user_image:
                    print(f"Изображение: {user_image}")
                else:
                    logging.info(f"Изображение отсутствует")

            # Проверяем транскрибацию голосового сообщения
            if message.get("audio"):
                audio_transcription = message.get("audio", {}).get("audio_transcription", {}).get("text")
                if audio_transcription:
                    logging.info(f"Транскрибация голосового сообщения: {audio_transcription}")
                else:
                    logging.info(f"Транскрибация отсутствует")

            # Проверяем видео
            if message.get("video"):
                user_video = message.get("video", {}).get("url")
                if user_video:
                    logging.info(f"Видео: {user_video}")
                else:
                    logging.info(f"Видео отсутствует")


        return user_id, user_name, user_message, audio_transcription, user_image, user_share, user_story
    
    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e