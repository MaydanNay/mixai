import logging

from src.modules.bots.utils.process_user_audio import transcribe_audio_url

async def handler_instagram(user_id, user_attachment, user_reply_to):
    try:
        # Инициализация переменных
        user_audio_url = user_audio_transcription = user_image = user_share = user_story = user_reply_to_message_id = None

        if isinstance(user_attachment, list) and user_attachment:
            # user_attachment = user_attachment[0]

            # user_message_type = user_attachment.get("type")
            for attachment in user_attachment:
                message_type = attachment.get("type")
                user_message_payload = user_attachment.get("payload", {}).get("url")

                # Получаем изображение
                if message_type == "image":
                    user_image = user_message_payload
                    logging.info(f"Изображение: {user_image if user_image else 'Отсутствует'}")

                # Получаем транскрибацию
                if message_type == "audio":
                    user_audio_url, user_audio_transcription = await transcribe_audio_url(user_id, user_message_payload, message_type, "instagram")
                    logging.info(f"Транскрибация: {user_audio_transcription if user_audio_transcription else 'Отсутствует'}")

                # Получаем пост
                if message_type == "share":
                    user_share = user_message_payload
                    logging.info(f"Пост: {user_share if user_share else 'Отсутствует'}")

                # Получаем видео
                if message_type == "video":
                    video = user_message_payload
                    logging.info(f"Видео: {video if video else 'Отсутствует'}")

        # Получаем историю
        if user_reply_to.get("story"):
            user_story = user_reply_to.get("story", {}).get("url")
            logging.info(f"История: {user_story if user_story else 'Отсутствует'}")
        
        # Получаем ID сообщения
        if user_reply_to.get("mid"):
            user_reply_to_message_id = user_reply_to.get("mid")
            logging.info(f"ID сообщения на которое поступил ответ: {user_reply_to_message_id}")

        return user_audio_url, user_audio_transcription, user_image, user_share, user_story, user_reply_to_message_id
        # return {
        #     "audio_url": user_audio_url,
        #     "audio_transcription": user_audio_transcription,
        #     "image_url": user_image,
        #     "share_url": user_share,
        #     "story_url": user_story,
        #     "reply_id": user_reply_to_message_id
        # }
    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e