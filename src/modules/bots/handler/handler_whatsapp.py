import logging

from src.modules.bots.utils.process_user_audio import transcribe_audio_url

async def handler_whatsapp(user_id, user_attachment, user_reply_to, access_token=None):
    try:
        # Инициализация переменных
        user_share = user_story = user_reply_to_message_id = None

        if isinstance(user_attachment, list) and user_attachment:
            user_images = []
            user_audio_urls = []
            user_audio_transcriptions = []
            for attachment in user_attachment:
                message_type = attachment.get("type")
                user_message_payload = attachment.get("payload", {}).get("url")

                # Получаем изображение
                if message_type == "image":
                    user_images.append(user_message_payload)
                    logging.info(f"Изображение: {user_images}")

                # Получаем транскрибацию
                if message_type == "audio":
                    url, transcription = await transcribe_audio_url(user_id, user_message_payload, message_type, "waba", access_token)
                    user_audio_urls.append(url)
                    user_audio_transcriptions.append(transcription)
                    logging.info(f"Транскрибация: {user_audio_transcriptions}")

                # Получаем пост
                if message_type == "share":
                    user_share = user_message_payload
                    logging.info(f"Пост: {user_share}")

                # Получаем видео
                if message_type == "video":
                    video = user_message_payload
                    logging.info(f"Видео: {video}")

        # Получаем историю
        if user_reply_to.get("story"):
            user_story = user_reply_to.get("story", {}).get("url")
            logging.info(f"История: {user_story}")
        
        # Получаем ID сообщения
        if user_reply_to.get("mid"):
            user_reply_to_message_id = user_reply_to.get("mid")
            logging.info(f"ID сообщения на которое поступил ответ: {user_reply_to_message_id}")

        return {
            "audio_url": user_audio_urls,
            "audio_transcription": user_audio_transcriptions,
            "image_url": user_images,
            "share_url": user_share,
            "story_url": user_story,
            "reply_id": user_reply_to_message_id
        }
    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e