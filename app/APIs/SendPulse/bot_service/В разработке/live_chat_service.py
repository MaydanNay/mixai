# import logging
# import json
# from AI_consultant.message_process.content import add_message

# def service_process(data, service):
#     try:
#         # Инициализация переменных
#         user_id = user_name = user_message = user_image = audio_transcription = None

#         if service == "instagram":
#             user_id = str(data.get('contact', {}).get('id'))
#             user_name = str(data.get('contact', {}).get('username'))
#             user_message = str(data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {}).get('text'))

#         elif service == "whatsapp":
#             user_id = str(data.get('contact', {}).get('id'))
#             user_name = str(data.get('contact', {}).get('username'))
#             user_message = str(data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {}).get('text', {}).get('body'))

#         elif service == "telegram":
#             user_id = str(data.get('info', {}).get('message', {}).get('channel_data', {}).get('chat_id'))
#             user_name = str(data.get('contact', {}).get('username'))
#             user_message = str(data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {}).get('text'))

#         elif service == "live_chat":
#             user_id = str(data.get('contact', {}).get('id'))
#             user_message = str(data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {}).get('text'))
#             user_name = None
        
#         else:
#             raise ValueError("Неизвестный сервис")
        
#         # message = data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {})

#         attachments = data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {}).get('attachments', [])
#         logging.info(f"attachments: {json.dumps(attachments, indent=4, ensure_ascii=False)}")
#         if not isinstance(attachments, list):
#             raise ValueError("attachments не является списком")
        
#         if isinstance(attachments, list) and attachments:

#             # Проверяем изображение
#             if attachments[0].get("type") == "image": 
#                 user_image = attachments[0].get("payload", {}).get("url")
#                 if user_image:
#                     logging.info(f"Изображение: {user_image}")
#                 else:
#                     logging.info(f"Изображение отсутствует")

#             # Проверяем транскрибацию
#             if attachments[0].get("audio_transcription") != None:
#                 audio_transcription = attachments[0].get("audio_transcription", {}).get("text")
#                 if audio_transcription:
#                     logging.info(f"Транскрибация голосового сообщения: {audio_transcription}")
#                 else:
#                     logging.info(f"Транскрибация отсутствует")

#             # Проверяем пост
#             if attachments[0].get("share") != None:
#                 user_share = attachments[0].get("type") == "share" and attachments[0].get("payload", {}).get("url")
#                 if user_share:
#                     logging.info(f"Пост от пользователя: {user_share}")
#                 else:
#                     logging.info(f"Пост от пользователя отсутствует")

#             # # Проверяем видео
#             # if attachments[0].get("video") != None:
#             #     video = attachments[0].get("type") == "video" and attachments[0].get("payload", {}).get("url")
#             #     if video:
#             #         print(f"Пост от пользователя: {video}")
#             #     else:
#             #         print(f"Пост от пользователя отсутствует")

#         # reply_to = data.get('info', {}).get('message', {}).get('channel_data', {}).get('message', {}).get('reply_to', [])
#         # logging.info(f"reply_to: {json.dumps(reply_to, indent=4, ensure_ascii=False)}")
        
#         # # Проверяем историю
#         # user_story = reply_to[0].get("story", {}).get("url")
#         # print(user_story)

#         # Передача данных в функцию add_message
#         # add_message(user_id, user_message, audio_transcription, user_image)
#         return user_id, user_name, user_message, audio_transcription, user_image
    
#     except Exception as e:
#         logging.error(f"Ошибка при извлечении данных: {e}")
#         raise e