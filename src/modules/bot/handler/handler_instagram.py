import logging
from src.modules.bot.utils.process_user_audio import transcribe_audio_url

async def handler_instagram(user_id, attachments, reply_to):
    try:
        # Инициализация переменных
        user_image = audio_transcription = user_share = user_story = message_id = None

        if isinstance(attachments, list) and attachments:
            attachment = attachments[0]
            user_message_type = attachment.get("type")
            user_message_payload = attachment.get("payload", {}).get("url")

            # Получаем изображение
            if user_message_type == "image": 
                user_image = user_message_payload
                logging.info(f"Изображение: {user_image if user_image else 'Отсутствует'}")

            # Получаем транскрибацию
            if user_message_type == "audio":
                audio_transcription = await transcribe_audio_url(user_id, user_message_payload, user_message_type)
                logging.info(f"Транскрибация: {audio_transcription if audio_transcription else 'Отсутствует'}")

            # Получаем пост
            if user_message_type == "share":
                user_share = attachment.get("payload", {}).get("url")
                logging.info(f"Пост: {user_share if user_share else 'Отсутствует'}")

            # Получаем видео
            if user_message_type == "video":
                video = attachment.get("payload", {}).get("url")
                logging.info(f"Видео: {video if video else 'Отсутствует'}")

        # Получаем историю
        if reply_to.get("story"):
            user_story = reply_to.get("story", {}).get("url")
            logging.info(f"История: {user_story if user_story else 'Отсутствует'}")
        
        # Получаем ID сообщения
        if reply_to.get("mid"):
            message_id = reply_to.get("mid")
            logging.info(f"ID сообщения на которое поступил ответ: {message_id}")

        return audio_transcription, user_image, user_share, user_story, message_id

    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e