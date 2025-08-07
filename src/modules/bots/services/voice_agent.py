# from openai import OpenAI
# from openai.agents import RealTimeAgent, OpenAIModel
# from openai.speech import Whisper, TTS

# # инициализация клиента (API-ключ хранится в OPENAI_API_KEY)
# client = OpenAI()

# # создаём RealTimeAgent с поддержкой распознавания речи и синтеза
# agent = RealTimeAgent(
#     client=client,
#     model=OpenAIModel.GPT_4o_VOICE,    # голосовая версия GPT-4o
#     speech_to_text=Whisper(),          # для STT
#     text_to_speech=TTS(                # для TTS; можно выбрать голос, например "alloy"
#         voice="alloy",
#         model="tts-1"                  # или "tts-1-hd" для HD-качества
#     ),
#     tools=[/* любые ваши tools, e.g. web_search */],
#     guardrails={/* ваши ограничения */},
# )

# # запуск диалога (stream=True — получаем аудио-фрагменты по мере готовности)
# stream = agent.create_conversation(
#     prompt="Здравствуйте! Чем могу помочь?",
#     stream=True,
# )

# # воспроизводим полученные аудиочанки
# for chunk in stream:
#     audio_bytes = chunk.audio  # raw PCM или WAV-данные
#     play_audio(audio_bytes)    # ваша функция для воспроизведения
