import logging
from tenacity import RetryError

from src.modules.bots.utils.retry import get_image_url_with_retry
from src.modules.bots.utils.process_user_audio import transcribe_audio_url

async def handler_whatsapp(user_id, user_attachment, user_reply_to, access_token=None):
    image_urls = []
    share_urls = []
    story_urls = []
    user_images = []
    user_audio_urls = []
    user_audio_transcriptions = None
    user_share = None
    user_story = None
    user_reply_to_message_id = None

    try:
        for attachment in user_attachment or []:
            mime = attachment.get("mime_type")
            url = attachment.get("url")

            if mime == "audio/ogg":
                audio_url, transcription = await transcribe_audio_url(
                    user_id, url, "audio", "whatsapp", access_token
                )
                user_audio_urls.append(audio_url)
                user_audio_transcriptions = transcription
                logging.info(f"[{user_id}] Транскрибация аудио: {transcription}")

            elif mime == "image/jpeg":
                user_images.append(url)
                image_urls = []
                for cdn_url in user_images:
                    try:
                        real = await get_image_url_with_retry(user_id, cdn_url, None, None, access_token)
                        if real:
                            image_urls.append(real)
                            logging.info(f"[{user_id}] Получено изображение: {url}")
                    except RetryError:
                        logging.error(f"[{user_id}] превысили retry для {cdn_url}")

            elif mime == "share":
                try:
                    user_share = url
                    share_urls = await get_image_url_with_retry(user_id, None, user_share, None, access_token)
                except RetryError:
                    logging.error(f"[{user_id}] превысили retry для {cdn_url}")
                logging.info(f"[{user_id}] Получен шэр: {url}")

            elif mime == "video":
                video = url
                logging.info(f"[{user_id}] Получено видео: {url}")

        # Разбираем ответ на историю
        if user_reply_to and user_reply_to.get("story"):
            try:
                user_story = user_reply_to["story"].get("url")
                story_urls = await get_image_url_with_retry(user_id, None, None, cdn_url, access_token)
            except RetryError:
                logging.error(f"[{user_id}] превысили retry для {cdn_url}")
            logging.info(f"[{user_id}] История: {user_story}")

        # Разбираем ID исходного сообщения
        if user_reply_to and user_reply_to.get("mid"):
            user_reply_to_message_id = user_reply_to["mid"]
            logging.info(f"[{user_id}] Ответ на сообщение ID: {user_reply_to_message_id}")

        return {
            "base_url": {"type": "image", "payload": { "url": url }},
            "audio_url": user_audio_urls,
            "audio_transcription": user_audio_transcriptions,
            "image_url": image_urls,
            "share_url": share_urls,
            "story_url": story_urls,
            "reply_id": user_reply_to_message_id
        }
    except Exception as e:
        logging.error(f"[{user_id}] Ошибка при извлечении данных: {e}")
        raise