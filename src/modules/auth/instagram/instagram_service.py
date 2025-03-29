def instagram_service(data, bot_service):
    """
    Обрабатывает входящие данные webhook от Instagram и извлекает необходимые параметры.
    """
    # Извлекаем первую запись из списка entry
    entry = data.get("entry", [{}])[0]

    # Используем id записи в качестве bot_id (либо можно задать статически)
    bot_id = entry.get("id", "default_bot_id")
    # Задаем имя бота по умолчанию
    bot_name = "InstagramBot"

    # Инициализируем переменные для данных пользователя
    user_id = None
    user_name = None
    user_text_message = None
    user_audio_transcription = None  # Если аудио передается, его транскрипция может быть здесь
    user_url_image = None
    user_url_share = None
    user_url_story = None
    user_message_id = None

    # Извлекаем список изменений
    changes = entry.get("changes", [])
    for change in changes:
        field = change.get("field")
        value = change.get("value", {})

        if field == "comments":
            # Для события комментариев предполагаем наличие следующих полей:
            user_text_message = value.get("comment_text")
            user_message_id = value.get("comment_id")
            user_id = value.get("user_id")
            user_name = value.get("user_name")
        elif field == "mentions":
            user_text_message = value.get("mention_text")
            user_id = value.get("user_id")
            user_name = value.get("user_name")
        elif field == "live_comments":
            user_text_message = value.get("live_comment_text")
            user_message_id = value.get("comment_id")
            user_id = value.get("user_id")
            user_name = value.get("user_name")

        # Дополнительно: если в payload присутствуют URL изображения или истории, извлекаем их
        if "image_url" in value:
            user_url_image = value.get("image_url")
        if "share_url" in value:
            user_url_share = value.get("share_url")
        if "story_url" in value:
            user_url_story = value.get("story_url")

    return (
        bot_id,
        bot_name,
        user_id,
        user_name,
        user_text_message,
        user_audio_transcription,
        user_url_image,
        user_url_share,
        user_url_story,
        user_message_id
    )
