import logging

def instagram_service(data, service):
    try:
        # Инициализация переменных
        user_id = user_name = user_message = user_image = audio_transcription = user_share = user_story = message_id = None
        media = data.get('info', {}).get('message', {}).get('channel_data', {}).get('media')
        message = data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {})
        
        if service == "instagram":
            user_id = str(data.get('contact', {}).get('id'))
            user_name = str(data.get('contact', {}).get('username'))

            # Проверяем текстовое сообщение
            if message.get("text"): 
                user_message = str(message.get('text'))
                if user_message:
                    logging.info(f"Текстовое сообщение: {user_message}")
                else:
                    logging.info(f"Текстовое сообщение отсутствует")

        attachments = message.get('attachments', [])
        if not isinstance(attachments, list):
            logging.info("attachments не является списком")

        # Если attachments является списком и содержит элементы
        if isinstance(attachments, list) and attachments:
            attachment = attachments[0]
            
            # Проверяем изображение
            if attachment.get("type") == "image": 
                user_image = attachment.get("payload", {}).get("url")
                logging.info(f"Изображение: {user_image if user_image else 'Отсутствует'}")

            # Проверяем транскрибацию
            if attachment.get("audio_transcription") is not None:
                audio_transcription = attachment.get("audio_transcription", {}).get("text")
                logging.info(f"Транскрибация: {audio_transcription if audio_transcription else 'Отсутствует'}")

            # Проверяем пост
            if attachment.get("type") == "share":
                user_share = attachment.get("payload", {}).get("url")
                logging.info(f"Пост: {user_share if user_share else 'Отсутствует'}")

            # Проверяем видео
            if attachment.get("type") == "video":
                video = attachment.get("payload", {}).get("url")
                logging.info(f"Видео: {video if video else 'Отсутствует'}")

        # Проверяем историю
        reply_to = message.get("reply_to", {})
        if reply_to.get("story"):
            user_story = reply_to.get("story", {}).get("url")
            logging.info(f"История: {user_story if user_story else 'Отсутствует'}")
        
        if reply_to.get("mid"):
            message_id = reply_to.get("mid")
            # logging.info(f"ID сообщения на которое поступил ответ: {message_id}")

        return user_id, user_name, user_message, audio_transcription, user_image, user_share, user_story, message_id

    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e