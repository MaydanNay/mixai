import logging

def instagram_service(data, service):
    """
    Обрабатывает данные, полученные от Instagram, и извлекает информацию о пользователе и содержимом сообщения.

    Возвращаемое значение:
        tuple: Кортеж, содержащий:
            - user_id (str): Идентификатор пользователя.
            - user_name (str): Имя пользователя.
            - user_message (str): Текстовое сообщение.
            - audio_transcription (str): Текст транскрибированного аудио-сообщения.
            - user_image (str): URL изображения.
            - user_share (str): URL поста (share).
            - user_story (str): URL истории.
            - message_id (str): Идентификатор сообщения, на которое был дан ответ.
    """
    try:
        # Инициализация переменных
        user_id = user_name = user_text_message = user_url_image = user_audio_transcription = user_url_share = user_url_story = user_message_id = None
        media = data.get('info', {}).get('message', {}).get('channel_data', {}).get('media')
        message = data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {})
        
        if service == "instagram":
            user_id = str(data.get('contact', {}).get('id'))
            user_name = str(data.get('contact', {}).get('username'))

            # Проверяем текстовое сообщение
            if message.get("text"): 
                user_text_message = str(message.get('text'))
                if user_text_message:
                    logging.info(f"Текстовое сообщение: {user_text_message}")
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
                user_url_image = attachment.get("payload", {}).get("url")
                logging.info(f"Изображение: {user_url_image if user_url_image else 'Отсутствует'}")

            # Проверяем транскрибацию
            if attachment.get("audio_transcription") is not None:
                user_audio_transcription = attachment.get("audio_transcription", {}).get("text")
                logging.info(f"Транскрибация: {user_audio_transcription if user_audio_transcription else 'Отсутствует'}")

            # Проверяем пост
            if attachment.get("type") == "share":
                user_url_share = attachment.get("payload", {}).get("url")
                logging.info(f"Пост: {user_url_share if user_url_share else 'Отсутствует'}")

            # Проверяем видео
            if attachment.get("type") == "video":
                video = attachment.get("payload", {}).get("url")
                logging.info(f"Видео: {video if video else 'Отсутствует'}")

        # Проверяем историю
        reply_to = message.get("reply_to", {})
        if reply_to.get("story"):
            user_url_story = reply_to.get("story", {}).get("url")
            logging.info(f"История: {user_url_story if user_url_story else 'Отсутствует'}")
        
        if reply_to.get("mid"):
            user_message_id = reply_to.get("mid")
            # logging.info(f"ID сообщения на которое поступил ответ: {message_id}")

        return user_id, user_name, user_text_message, user_audio_transcription, user_url_image, user_url_share, user_url_story, user_message_id
    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e