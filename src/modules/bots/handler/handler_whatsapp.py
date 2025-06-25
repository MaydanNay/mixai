# import logging
# from src.modules.bots.utils.process_user_audio import transcribe_audio_url

# async def handler_whatsapp(user_id, user_attachment, user_reply_to):
#     try:
#         # Инициализация переменных
#         user_audio_transcription = user_image = user_share = user_story = user_reply_to_message_id = None

#         if isinstance(user_attachment, list) and user_attachment:
#             url = user_attachment[0]
#             user_image = url
#             logging.info(f"Изображение: {user_image}")

#             user_message_type = user_attachment.get("type")
#             user_message_payload = user_attachment.get("payload", {}).get("url")

#             # Получаем изображение
#             if user_message_type == "image": 
#                 user_image = user_message_payload
#                 logging.info(f"Изображение: {user_image if user_image else 'Отсутствует'}")

#             # Получаем транскрибацию
#             if user_message_type == "audio":
#                 user_audio_transcription = await transcribe_audio_url(user_id, user_message_payload, user_message_type)
#                 logging.info(f"Транскрибация: {user_audio_transcription if user_audio_transcription else 'Отсутствует'}")

#             # Получаем пост
#             if user_message_type == "share":
#                 user_share = user_attachment.get("payload", {}).get("url")
#                 logging.info(f"Пост: {user_share if user_share else 'Отсутствует'}")

#             # Получаем видео
#             if user_message_type == "video":
#                 video = user_attachment.get("payload", {}).get("url")
#                 logging.info(f"Видео: {video if video else 'Отсутствует'}")

#         # Получаем историю
#         if user_reply_to.get("story"):
#             user_story = user_reply_to.get("story", {}).get("url")
#             logging.info(f"История: {user_story if user_story else 'Отсутствует'}")
        
#         # Получаем ID сообщения
#         if user_reply_to.get("mid"):
#             user_reply_to_message_id = user_reply_to.get("mid")
#             logging.info(f"ID сообщения на которое поступил ответ: {user_reply_to_message_id}")

#         return user_audio_transcription, user_image, user_share, user_story, user_reply_to_message_id
#     except Exception as e:
#         logging.error(f"Ошибка при извлечении данных: {e}")
#         raise e


import logging

from src.modules.bots.utils.process_user_audio import transcribe_audio_url

async def handler_whatsapp(user_id, user_attachment, user_reply_to, message_type=None, access_token=None):
    try:
        # Инициализация переменных
        user_audio_transcription = user_image = user_share = user_story = user_reply_to_message_id = None

        if isinstance(user_attachment, list) and user_attachment:
            url = user_attachment[0]  # Берем первый URL из списка

            if message_type == "image":
                user_image = url
                logging.info(f"Изображение: {user_image if user_image else 'Отсутствует'}")
            elif message_type == "audio":
                user_audio_transcription = await transcribe_audio_url(user_id, url, message_type, access_token)
                logging.info(f"Транскрибация: {user_audio_transcription if user_audio_transcription else 'Отсутствует'}")
            elif message_type == "share":
                user_share = url
                logging.info(f"Пост: {user_share if user_share else 'Отсутствует'}")
            elif message_type == "video":
                logging.info(f"Видео: {url if url else 'Отсутствует'}")

        # Получаем историю
        if isinstance(user_reply_to, dict) and user_reply_to.get("story"):
            user_story = user_reply_to.get("story", {}).get("url")
            logging.info(f"История: {user_story if user_story else 'Отсутствует'}")
        
        # Получаем ID сообщения
        if isinstance(user_reply_to, dict) and user_reply_to.get("mid"):
            user_reply_to_message_id = user_reply_to.get("mid")
            logging.info(f"ID сообщения на которое поступил ответ: {user_reply_to_message_id}")

        return user_audio_transcription, user_image, user_share, user_story, user_reply_to_message_id
    except Exception as e:
        logging.error(f"Ошибка при извлечении данных: {e}")
        raise e