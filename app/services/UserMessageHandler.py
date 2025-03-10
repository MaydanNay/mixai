import asyncio
import logging
import time
import os
from collections import deque
from utils.download_image import url_image
from APIs.SendPulse.api.SendPulseAPI import sendpulse
from AI_consultant.AI_consultant import ai_consultant

UPLOAD_FOLDER = os.path.join(os.getcwd(), 'user_images')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
url_images = os.getenv('URL_IMAGES')

class UserMessageHandler:
    def __init__(self, batch_timeout: int = 7, process_callback=None, cleanup_timeout: int = 2 * 60):
        """
        Инициализирует менеджер пакетов.
        batch_timeout – время (в секундах), в течение которого сообщения объединяются в один пакет.
        cleanup_timeout – время неактивности (в секундах) для удаления данных пользователя.
        process_callback – callback, вызываемый для обработки сформированного пакета.
        """
        self.user_batches = {}  # Структура: { user_id: { "current_batch": dict, "batch_queue": deque, "batch_start": float } }
        self.last_activity = {}  # { user_id: last_activity_timestamp }

        self.lock = asyncio.Lock()
        self.condition = asyncio.Condition(self.lock)

        self.batch_timeout = batch_timeout
        self.cleanup_timeout = cleanup_timeout
        self.process_callback = process_callback

        # Фоновая задача не запускается в конструкторе, так как нет гарантии, что event loop уже запущен.
        self.processor_task = None

    async def start(self):
        """
        Запускает фоновую задачу обработки пакетов.
        Этот метод следует вызывать после запуска event loop (например, в стартапе приложения).
        """
        self.processor_task = asyncio.create_task(self._process_batches())

    async def _start_new_batch(self, user_id: str) -> None:
        batch = {"messages": [], "images": []}
        if user_id not in self.user_batches:
            self.user_batches[user_id] = {"current_batch": None, "batch_queue": deque(), "batch_start": None}
        self.user_batches[user_id]["current_batch"] = batch
        self.user_batches[user_id]["batch_start"] = time.time()
        self.last_activity[user_id] = time.time()
        logging.debug(f"[{user_id}] Начат новый пакет.")

    async def _finalize_batch(self, user_id: str) -> None:
        user_data = self.user_batches.get(user_id)
        if user_data and user_data["current_batch"] is not None:
            batch = user_data["current_batch"]
            if batch["messages"] or batch["images"]:
                user_data["batch_queue"].append(batch)
                self.condition.notify_all()
            user_data["current_batch"] = None
            user_data["batch_start"] = None

    async def add_message(self, user_id: str, user_message: str = None, audio_transcription: str = None,
                          user_image: str = None, user_share: str = None, user_story: str = None, message_id: str = None) -> None:
        async with self.lock:
            if user_id not in self.user_batches or self.user_batches[user_id]["current_batch"] is None:
                await self._start_new_batch(user_id)
            current_batch = self.user_batches[user_id]["current_batch"]
            self.last_activity[user_id] = time.time()

            if user_message:
                current_batch["messages"].append(user_message)

            if audio_transcription:
                current_batch["messages"].append(audio_transcription)

            if message_id is not None:
                processed_message = await sendpulse.get_list_message_by_id(user_id, message_id)
                if processed_message is not None:
                    current_batch["messages"].append(
                        f"Твое предыдущее сообщение, на который я ответил: {processed_message}"
                    )

            if user_image or user_share or user_story:
                image_url = await url_image(user_id, user_image, user_share, user_story)
                if image_url:
                    current_batch["images"].append(image_url)
                    logging.info(f"[{user_id}] Добавлено изображение: {image_url} "
                                 f"(Параметры: image={user_image}, share={user_share}, story={user_story})")
                else:
                    logging.warning(f"[{user_id}] Не удалось получить URL изображения "
                                    f"(Параметры: image={user_image}, share={user_share}, story={user_story})")

    def get_combined_content(self, batch: dict) -> list:
        combined_text = " | ".join(batch["messages"])
        content = [{"type": "text", "text": combined_text}] if combined_text else []

        for image_url in batch["images"]:
            if image_url:
                content.append({"type": "image_url", "image_url": {"url": image_url}})
            else:
                logging.warning(f"[Не удалось] Изображение недоступно по URL: {image_url}")
        return content

    async def get_next_batch(self, user_id: str) -> dict:
        async with self.lock:
            user_data = self.user_batches.get(user_id)
            if user_data and user_data["batch_queue"]:
                return user_data["batch_queue"].popleft()
            else:
                logging.debug(f"[{user_id}] Нет пакетов в очереди.")
                return None

    async def send_message_to_assistant(self, user_id: str, timeout: int = None) -> list:
        start_wait = time.time()
        batch = await self.get_next_batch(user_id)
        async with self.condition:
            while not batch:
                remaining = None
                if timeout:
                    elapsed = time.time() - start_wait
                    remaining = max(0, timeout - elapsed)
                    if remaining == 0:
                        break
                try:
                    await asyncio.wait_for(self.condition.wait(), timeout=remaining)
                except asyncio.TimeoutError:
                    break
                batch = await self.get_next_batch(user_id)

        if not batch:
            return None

        content = self.get_combined_content(batch)
        return content

    async def _process_batches(self):
        while True:
            current_time = time.time()
            batches_to_process = []

            async with self.lock:
                for user_id, user_data in list(self.user_batches.items()):
                    if user_data["current_batch"] is not None and user_data["batch_start"] is not None:
                        if current_time - user_data["batch_start"] >= self.batch_timeout:
                            await self._finalize_batch(user_id)
                    
                    while user_data["batch_queue"]:
                        batch = user_data["batch_queue"].popleft()
                        batches_to_process.append((user_id, batch))

                for user_id in list(self.last_activity.keys()):
                    if current_time - self.last_activity[user_id] > self.cleanup_timeout:
                        user_data = self.user_batches.get(user_id)
                        if user_data and user_data["current_batch"] is None and not user_data["batch_queue"]:
                            del self.user_batches[user_id]
                            del self.last_activity[user_id]
                            logging.info(f"[{user_id}] Данные очищены из памяти (неактивность).")

            for user_id, batch in batches_to_process:
                try:
                    content = self.get_combined_content(batch)
                    if self.process_callback:
                        asyncio.create_task(self.process_callback(user_id, content))
                    else:
                        logging.info(f"[{user_id}] Нет callback для обработки пакета.")
                except Exception as e:
                    logging.error(f"[{user_id}] Ошибка обработки пакета: {e}")

            await asyncio.sleep(1)

    async def flush_all(self):
        async with self.lock:
            for user_id, user_data in self.user_batches.items():
                if user_data["current_batch"] is not None:
                    await self._finalize_batch(user_id)
            self.condition.notify_all()
            logging.info("Все активные пакеты завершены (flush_all).")

    async def wait_for_all_batches(self, timeout=60):
        start_time = time.time()
        while time.time() - start_time < timeout:
            async with self.lock:
                pending = any(
                    user_data["current_batch"] is not None or user_data["batch_queue"]
                    for user_data in self.user_batches.values()
                )
            if not pending:
                logging.info("Все пакеты обработаны.")
                return
            await asyncio.sleep(1)
        logging.info("Ожидание завершения пакетов завершено по таймауту.")

async def process_callback(user_id, content):
    from datetime import datetime, timezone, timedelta

    rk_timezone = timezone(timedelta(hours=5))
    now = datetime.now(rk_timezone)
    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")

    modified = False
    for item in content:
        if item.get("type") == "text":
            original_text = item.get("text", "")
            item["text"] = f"Дата и время: {current_date} - {current_time}.\n\nСообщение от пользователя: {original_text}"
            modified = True
            break
    if not modified:
        content.insert(0, {"type": "text", "text": f"Сегодня {current_date}, текущее время {current_time}."})

    logging.info(f"[{user_id}] Callback: получен пакет: {content}")
    response = await ai_consultant.dispatch_user_message(user_id, content)
    return response

# Создаем экземпляр UserMessageHandler
user_message_handler = UserMessageHandler(batch_timeout=7, process_callback=process_callback)


# import logging
# import time
# import threading
# import asyncio
# import os
# from dotenv import load_dotenv
# from collections import deque
# from concurrent.futures import ThreadPoolExecutor
# from utils.download_image import url_image
# from APIs.SendPulse.api.SendPulseAPI import sendpulse
# from AI_consultant.AI_consultant import ai_consultant

# UPLOAD_FOLDER = os.path.join(os.getcwd(), 'user_images')
# os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# load_dotenv(".env")
# url_images = os.getenv('URL_IMAGES')

# class UserMessageHandler:
#     def __init__(self, batch_timeout: int = 7, process_callback=None, cleanup_timeout: int = 2 * 60):
#         """
#         Инициализирует менеджер пакетов.
#         batch_timeout – время (в секундах), в течение которого сообщения объединяются в один пакет.
#         cleanup_timeout – время неактивности (в секундах) для удаления данных пользователя.
#         process_callback – callback, вызываемый для обработки сформированного пакета.
#         """
#         self.user_batches = {}
#         self.last_activity = {}

#         self.lock = threading.RLock()
#         self.condition = threading.Condition(self.lock)

#         self.batch_timeout = batch_timeout
#         self.cleanup_timeout = cleanup_timeout
#         self.process_callback = process_callback

#         # Пул потоков для параллельной обработки пакетов (до 1000 одновременно)
#         self.executor = ThreadPoolExecutor(max_workers=1000)

#         # Фоновый поток для контроля пакетирования и очистки
#         self.processor_thread = threading.Thread(target=self._process_batches, daemon=True)
#         self.processor_thread.start()

#         bot_id = None

#     def _start_new_batch(self, user_id: str) -> None:
#         """
#         Создает новый пакет для пользователя и устанавливает время его создания.
#         """
#         batch = {"messages": [], "images": []}

#         with self.lock:
#             if user_id not in self.user_batches:
#                 self.user_batches[user_id] = {"current_batch": None, "batch_queue": deque(), "batch_start": None}
#             self.user_batches[user_id]["current_batch"] = batch
#             self.user_batches[user_id]["batch_start"] = time.time()
#             self.last_activity[user_id] = time.time()
#             logging.debug(f"[{user_id}] Начат новый пакет.")

#     def _finalize_batch(self, user_id: str) -> None:
#         """
#         Завершает текущий пакет пользователя (если в нем есть сообщения или изображения)
#         и перемещает его в очередь для обработки.
#         """
#         with self.lock:
#             user_data = self.user_batches.get(user_id)

#             if user_data and user_data["current_batch"] is not None:
#                 batch = user_data["current_batch"]

#                 if batch["messages"] or batch["images"]:
#                     user_data["batch_queue"].append(batch)
#                     self.condition.notify_all()

#                 user_data["current_batch"] = None
#                 user_data["batch_start"] = None

#     async def add_message(self, user_id: str, user_message: str = None, audio_transcription: str = None,
#                     user_image: str = None, user_share: str = None, user_story: str = None, message_id: str = None) -> None:
#         """
#         Добавляет сообщение (и/или изображение/транскрипцию) в текущий пакет для пользователя.
#         Если активный пакет отсутствует, он создается.
#         """
#         with self.lock:
#             if user_id not in self.user_batches or self.user_batches[user_id]["current_batch"] is None:
#                 self._start_new_batch(user_id)
#             current_batch = self.user_batches[user_id]["current_batch"]
#             self.last_activity[user_id] = time.time()

#             if user_message:
#                 current_batch["messages"].append(user_message)

#             if audio_transcription:
#                 current_batch["messages"].append(audio_transcription)

#             if message_id is not None:
#                 processed_message = await sendpulse.get_list_message_by_id(user_id, message_id)
#                 if processed_message is not None:
#                     current_batch["messages"].append(
#                         f"Твое предыдущее сообщение, на который я ответил: {processed_message}"
#                     )

#             if user_image or user_share or user_story:
#                 image_url = await url_image(user_id, user_image, user_share, user_story)
#                 if image_url:
#                     current_batch["images"].append(image_url)
#                     logging.info(f"[{user_id}] Добавлено изображение: {image_url} (Параметры: image={user_image}, share={user_share}, story={user_story})")
#                 else:
#                     logging.warning(f"[{user_id}] Не удалось получить URL изображения (Параметры: image={user_image}, share={user_share}, story={user_story})")

#     def get_combined_content(self, batch: dict) -> list:
#         """
#         Объединяет сообщения и изображения пакета в единый формат для отправки.
#         """

#         combined_text = " | ".join(batch["messages"])
#         content = [{"type": "text", "text": combined_text}] if combined_text else []

#         for image_url in batch["images"]:
#             if image_url:
#                 content.append({"type": "image_url", "image_url": {"url": image_url}})
#             else:
#                 logging.warning(f"[Не удалось] Изображение недоступно по URL: {image_url}")

#         return content



#     def get_next_batch(self, user_id: str) -> dict:
#         """
#         Извлекает следующий готовый пакет из очереди для пользователя.
#         """
#         with self.lock:
#             user_data = self.user_batches.get(user_id)

#             if user_data and user_data["batch_queue"]:
#                 return user_data["batch_queue"].popleft()
#             else:
#                 logging.debug(f"[{user_id}] Нет пакетов в очереди.")
#                 return None

#     def send_message_to_assistant(self, user_id: str, timeout: int = None) -> list:
#         """
#         Ждет формирования пакета для пользователя и возвращает его содержимое.
#         Использует condition для ожидания с вычислением оставшегося времени.
#         """
#         with self.condition:
#             start_wait = time.time()
#             batch = self.get_next_batch(user_id)

#             while not batch:
#                 remaining = None

#                 if timeout:
#                     elapsed = time.time() - start_wait
#                     remaining = max(0, timeout - elapsed)
#                     if remaining == 0:
#                         break
#                 self.condition.wait(timeout=remaining)
#                 batch = self.get_next_batch(user_id)

#         if not batch:
#             return None
        
#         content = self.get_combined_content(batch)
#         return content

#     def _process_batches(self):
#         """
#         Фоновый поток:
#          - Завершает активные пакеты, если время их формирования превышает batch_timeout.
#          - Собирает готовые пакеты для всех пользователей.
#          - Обрабатывает каждый пакет параллельно через executor.
#          - Очищает данные неактивных пользователей.
#         """
#         while True:
#             current_time = time.time()
#             batches_to_process = []  # Список (user_id, batch)

#             with self.lock:
#                 for user_id, user_data in list(self.user_batches.items()):

#                     # Если активный пакет существует и его время превышает batch_timeout, завершаем его
#                     if user_data["current_batch"] is not None and user_data["batch_start"] is not None:
#                         if current_time - user_data["batch_start"] >= self.batch_timeout:
#                             self._finalize_batch(user_id)
                    
#                     # Собираем готовые пакеты
#                     while user_data["batch_queue"]:
#                         batch = user_data["batch_queue"].popleft()
#                         batches_to_process.append((user_id, batch))
                
#                 # Очистка данных неактивных пользователей
#                 for user_id in list(self.last_activity.keys()):
                    
#                     if current_time - self.last_activity[user_id] > self.cleanup_timeout:
#                         user_data = self.user_batches.get(user_id)
                        
#                         if user_data and user_data["current_batch"] is None and not user_data["batch_queue"]:
#                             del self.user_batches[user_id]
#                             del self.last_activity[user_id]
#                             logging.info(f"[{user_id}] Данные очищены из памяти (неактивность).")
            
#             for user_id, batch in batches_to_process:
#                 try:
#                     content = self.get_combined_content(batch)
#                     if self.process_callback:
#                         self.executor.submit(asyncio.run, self.process_callback(user_id, content))
#                     else:
#                         logging.info(f"[{user_id}] Нет callback для обработки пакета.")
                
#                 except Exception as e:
#                     logging.error(f"[{user_id}] Ошибка обработки пакета: {e}")
            
#             time.sleep(1)

#     def flush_all(self):
#         """
#         Завершает все активные пакеты для всех пользователей и уведомляет condition,
#         чтобы гарантировать, что все пакеты будут обработаны.
#         """
#         with self.lock:
#             for user_id, user_data in self.user_batches.items():
#                 if user_data["current_batch"] is not None:
#                     self._finalize_batch(user_id)
#             self.condition.notify_all()
#             logging.info("Все активные пакеты завершены (flush_all).")

#     def wait_for_all_batches(self, timeout=60):
#         """
#         Ожидает, пока у всех пользователей не останутся активные пакеты и очереди, либо до истечения таймаута.
#         """
#         start_time = time.time()
#         while time.time() - start_time < timeout:  
#             with self.lock:
#                 pending = any(
#                     user_data["current_batch"] is not None or user_data["batch_queue"]
#                     for user_data in self.user_batches.values()
#                 )   
#             if not pending:
#                 logging.info("Все пакеты обработаны.")
#                 return
            
#             time.sleep(1)
#         logging.info("Ожидание завершения пакетов завершено по таймауту.")

# async def process_callback(user_id, content):
#     from datetime import datetime, timezone, timedelta

#     # Устанавливаем часовой пояс РК (UTC+5)
#     rk_timezone = timezone(timedelta(hours=5))
#     now = datetime.now(rk_timezone)
#     current_date = now.strftime("%Y-%m-%d")
#     current_time = now.strftime("%H:%M")
    
#     # Добавляем информацию о текущей дате и времени в текстовое сообщение пакета
#     modified = False
#     for item in content:
#         if item.get("type") == "text":
#             original_text = item.get("text", "")
#             item["text"] = f"Дата и время: {current_date} - {current_time}.\n\nСообщение от пользователя: {original_text}"
#             modified = True
#             break
#     if not modified:
#         content.insert(0, {"type": "text", "text": f"Сегодня {current_date}, текущее время {current_time}."})
    
#     logging.info(f"[{user_id}] Callback: получен пакет: {content}")
    
#     # Отправляем сообщение ассистенту с добавленной информацией о дате и времени
#     response = await ai_consultant.dispatch_user_message(user_id, content)
#     return response

# # Создаем экземпляр UserMessageHandler с заданным batch_timeout и callback
# user_message_handler = UserMessageHandler(batch_timeout=7, process_callback=process_callback)