# import time
# import asyncio
# import logging
# from collections import deque
# from typing import Any, Dict, List, Optional
# from tenacity import retry, wait_exponential, stop_after_attempt, RetryError

# from src.modules.bot.utils.process_user_image import url_image
# from src.modules.bot.AI_Consultant.AI_consultant import AI_consultant
# from src.modules.connections.instagram.fetch_instagram_conversations import get_user_message_by_id

# # Тип для пакета пользователя
# UserBatch = Dict[str, Any]
# UserBatchesDict = Dict[str, Dict[str, Any]]

# # Вспомогательная функция для повторного запроса к get_user_message_by_id
# @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
# async def get_processed_message_with_retry(access_token: str, user_id: str, message_id: str) -> Optional[str]:
#     return await get_user_message_by_id(access_token, user_id, message_id)

# # Вспомогательная функция для повторного запроса к url_image
# @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
# async def get_image_url_with_retry(user_id: str, user_image: Optional[str], user_share: Optional[str], user_story: Optional[str]) -> Optional[str]:
#     return await url_image(user_id, user_image, user_share, user_story)

# class UserMessageHandler:
#     def __init__(self, bot_id: str, process_callback: Optional[Any] = None, access_token: str = None, cleanup_timeout: int = 2 * 60) -> None:
#         self.bot_id: str = bot_id
#         self.user_batches: UserBatchesDict = {}
#         self.last_activity: Dict[str, float] = {}

#         self.lock = asyncio.Lock()
#         self.condition = asyncio.Condition(self.lock)

#         self.batch_timeout = 5
#         self.cleanup_timeout = cleanup_timeout
#         self.process_callback = process_callback
#         self.processor_task: Optional[asyncio.Task] = None
#         self.access_token = access_token


#     # Запускает фоновую задачу обработки пакетов
#     async def start(self) -> None:
#         self.processor_task = asyncio.create_task(self._process_batches())
#         logging.info("Запущен фоновой процесс обработки пакетов.")


#     # Корректно останавливает фоновую задачу
#     async def stop(self) -> None:
#         if self.processor_task:
#             self.processor_task.cancel()
#             try:
#                 await self.processor_task
#             except asyncio.CancelledError:
#                 logging.info("Фоновая задача успешно отменена.")


#     # Инициализирует новый пакет (batch) для указанного пользователя
#     async def _start_new_batch(self, user_id: str) -> None:
#         """
#         Описание:
#             1. Создает новый объект batch с пустыми списками для сообщений и изображений.
#             2. Если для пользователя ещё не создана запись в user_batches, инициализирует её с полями:
#                 - "current_batch": текущий пакет (изначально None),
#                 - "batch_queue": очередь пакетов (deque),
#                 - "batch_start": время начала пакета.
#             3. Назначает новый пакет как текущий и фиксирует время начала.
#             4. Обновляет время последней активности пользователя.
#             5. Логирует сообщение об инициализации нового пакета.
#         """
#         batch: UserBatch = {"messages": [], "images": []}
#         if user_id not in self.user_batches:
#             self.user_batches[user_id] = {"current_batch": None, "batch_queue": deque(), "batch_start": None}
#         self.user_batches[user_id]["current_batch"] = batch
#         self.user_batches[user_id]["batch_start"] = time.time()
#         self.last_activity[user_id] = time.time()
#         logging.debug(f"[{user_id}] Начат новый пакет.")


#     # Завершает текущий пакет для указанного пользователя и, если пакет не пустой, добавляет его в очередь
#     async def _finalize_batch(self, user_id: str) -> None:
#         """
#         Описание:
#             1. Получает данные пользователя из user_batches.
#             2. Если существует текущий пакет (current_batch) для пользователя:
#             - Проверяет, содержит ли пакет сообщения или изображения.
#             - Если пакет не пустой, добавляет его в очередь (batch_queue) и уведомляет ожидающие задачи через self.condition.notify_all().
#             - Логирует завершение пакета.
#             3. Сбрасывает текущий пакет и время его начала.
#         """
#         user_data = self.user_batches.get(user_id)
#         if user_data and user_data["current_batch"] is not None:
#             batch = user_data["current_batch"]
#             if batch["messages"] or batch["images"]:
#                 user_data["batch_queue"].append(batch)
#                 self.condition.notify_all()
#                 logging.debug(f"[{user_id}] Пакет завершён и добавлен в очередь.")
#             user_data["current_batch"] = None
#             user_data["batch_start"] = None


#     # Добавляет входящие данные в текущий пакет для указанного пользователя
#     async def add_message(
#         self, user_id: str, 
#         user_text_message: Optional[str] = None, 
#         user_audio_transcription: Optional[str] = None,
#         user_url_image: Optional[str] = None, 
#         user_url_share: Optional[str] = None, 
#         user_url_story: Optional[str] = None, 
#         user_message_id: Optional[str] = None
#     ) -> None:
#         """
#         Описание:
#             1. Синхронно получает блокировку для безопасного доступа к пакетам.
#             2. Если для пользователя отсутствует активный пакет, инициализирует новый с помощью _start_new_batch.
#             3. Обновляет время последней активности пользователя.
#             4. Добавляет текстовое сообщение и аудио транскрипцию в список сообщений текущего пакета.
#             5. При наличии message_id выполняет попытку получить обработанное сообщение с повторными попытками;
#             в случае успеха добавляет его в пакет.
#             6. Если заданы параметры для изображения (user_image, user_share, user_story), пытается получить URL изображения 
#             с повторными попытками и, если успешно, добавляет его в список изображений текущего пакета.
#             7. Логирует информацию и ошибки, возникающие при выполнении операций.
#         """
#         if not user_id:
#             logging.error("add_message: получили пустой user_id!")
#             return
        
#         async with self.lock:
#             if user_id not in self.user_batches or self.user_batches[user_id]["current_batch"] is None:
#                 await self._start_new_batch(user_id)
#             current_batch = self.user_batches[user_id]["current_batch"]
#             self.last_activity[user_id] = time.time()

#             if user_text_message:
#                 current_batch["messages"].append(user_text_message)

#             if user_audio_transcription:
#                 current_batch["messages"].append(user_audio_transcription)

#             if user_message_id is not None:
#                 try:
#                     processed_message = await get_processed_message_with_retry(self.access_token, user_id, user_message_id)
#                     if processed_message is not None:
#                         current_batch["messages"].append(
#                             f"Твое предыдущее сообщение, на который я ответил: {processed_message}"
#                         )
#                 except RetryError as e:
#                     logging.error(f"[{user_id}] Повторные попытки получения сообщения по ID {user_message_id} исчерпаны: {e}")
#                 except Exception as e:
#                     logging.error(f"[{user_id}] Ошибка при получении сообщения по ID {user_message_id}: {e}")

#             if user_url_image or user_url_share or user_url_story:
#                 try:
#                     image_url = await get_image_url_with_retry(user_id, user_url_image, user_url_share, user_url_story)
#                     if image_url:
#                         current_batch["images"].append(image_url)
#                         logging.info(f"[{user_id}] Добавлено изображение: {image_url} "
#                                      f"(Параметры: image={user_url_image}, share={user_url_share}, story={user_url_story})")
#                     else:
#                         logging.warning(f"[{user_id}] Не удалось получить URL изображения "
#                                         f"(Параметры: image={user_url_image}, share={user_url_share}, story={user_url_story})")
#                 except RetryError as e:
#                     logging.error(f"[{user_id}] Повторные попытки получения URL изображения исчерпаны: {e}")
#                 except Exception as e:
#                     logging.error(f"[{user_id}] Ошибка при обработке изображения: {e}")


#     # Объединяет текстовые сообщения и изображения из пакета в единый формат для дальнейшей обработки
#     def get_combined_content(self, batch: UserBatch) -> List[Dict[str, Any]]:
#         """
#         Возвращаемое значение:
#             Список словарей, где:
#                 - Первый элемент содержит объединённый текст всех сообщений в формате:
#                     {"type": "text", "text": объединённый_текст}.
#                 - Каждый последующий элемент содержит URL изображения в формате:
#                     {"type": "image_url", "image_url": {"url": url}}.
#         """
#         combined_text = " | ".join(batch["messages"])
#         content: List[Dict[str, Any]] = [{"type": "text", "text": combined_text}] if combined_text else []
#         for image_url in batch["images"]:
#             if image_url:
#                 content.append({"type": "image_url", "image_url": {"url": image_url}})
#             else:
#                 logging.warning(f"[Не удалось] Изображение недоступно по URL: {image_url}")
#         return content


#     # Извлекает следующий пакет из очереди для указанного пользователя
#     async def get_next_batch(self, user_id: str) -> Optional[UserBatch]:
#         """
#         Описание:
#             1. Использует асинхронную блокировку для безопасного доступа к данным.
#             2. Проверяет, существует ли для пользователя очередь пакетов (batch_queue).
#             3. Если очередь не пуста, извлекает и возвращает первый пакет.
#             4. Если очередь пуста, логирует соответствующее сообщение и возвращает None.
#         """
#         async with self.lock:
#             user_data = self.user_batches.get(user_id)
#             if user_data and user_data["batch_queue"]:
#                 return user_data["batch_queue"].popleft()
#             else:
#                 logging.debug(f"[{user_id}] Нет пакетов в очереди.")
#                 return None


#     # Ожидает появления пакета для пользователя и возвращает сформированный контент
#     async def send_message_to_assistant(self, user_id: str, timeout: Optional[int] = None) -> Optional[List[Dict[str, Any]]]:
#         start_wait = time.time()
#         batch = await self.get_next_batch(user_id)
#         async with self.condition:
#             while not batch:
#                 remaining: Optional[float] = None
#                 if timeout:
#                     elapsed = time.time() - start_wait
#                     remaining = max(0, timeout - elapsed)
#                     if remaining == 0:
#                         break
#                 try:
#                     await asyncio.wait_for(self.condition.wait(), timeout=remaining)
#                 except asyncio.TimeoutError:
#                     break
#                 batch = await self.get_next_batch(user_id)
#         if not batch:
#             return None

#         return self.get_combined_content(batch)


#     # Фоновая задача, периодически проверяющая наличие готовых пакетов и вызывающая process_callback
#     async def _process_batches(self) -> None:
#         try:
#             while True:
#                 current_time = time.time()
#                 batches_to_process: List[tuple[str, UserBatch]] = []

#                 async with self.lock:
#                     for user_id, user_data in list(self.user_batches.items()):
#                         if user_data["current_batch"] is not None and user_data["batch_start"] is not None:
#                             if current_time - user_data["batch_start"] >= self.batch_timeout:
#                                 await self._finalize_batch(user_id)
                        
#                         while user_data["batch_queue"]:
#                             batch = user_data["batch_queue"].popleft()
#                             batches_to_process.append((user_id, batch))

#                     for user_id in list(self.last_activity.keys()):
#                         if current_time - self.last_activity[user_id] > self.cleanup_timeout:
#                             user_data = self.user_batches.get(user_id)
#                             if user_data and user_data["current_batch"] is None and not user_data["batch_queue"]:
#                                 del self.user_batches[user_id]
#                                 del self.last_activity[user_id]
#                                 logging.info(f"[{user_id}] Данные очищены из памяти (неактивность).")

#                 for user_id, batch in batches_to_process:
#                     try:
#                         content = self.get_combined_content(batch)
#                         if self.process_callback:
#                             asyncio.create_task(self.process_callback(self.access_token, self.bot_id, user_id, content))
#                         else:
#                             logging.info(f"[{user_id}] Нет callback для обработки пакета.")
#                     except Exception as e:
#                         logging.error(f"[{user_id}] Ошибка обработки пакета: {e}")
#                 await asyncio.sleep(1)
#         except asyncio.CancelledError:
#             logging.info("Фоновая задача _process_batches отменена.")
#             raise


#     # Завершает все активные пакеты и уведомляет ожидающие задачи
#     async def flush_all(self) -> None:
#         async with self.lock:
#             for user_id, user_data in self.user_batches.items():
#                 if user_data["current_batch"] is not None:
#                     await self._finalize_batch(user_id)
#             self.condition.notify_all()
#             logging.info("Все активные пакеты завершены (flush_all).")


#     # Ожидает обработки всех пакетов в течение заданного времени
#     async def wait_for_all_batches(self, timeout: int = 60) -> None:
#         start_time = time.time()
#         while time.time() - start_time < timeout:
#             async with self.lock:
#                 pending = any(
#                     user_data["current_batch"] is not None or user_data["batch_queue"]
#                     for user_data in self.user_batches.values()
#                 )
#             if not pending:
#                 logging.info("Все пакеты обработаны.")
#                 return
#             await asyncio.sleep(1)
#         logging.info("Ожидание завершения пакетов завершено по таймауту.")


# # Callback для обработки пакета сообщений с добавлением даты и время сообщения.
# async def process_callback(access_token: str, bot_id: str, user_id: str, content: List[Dict[str, Any]]) -> Any:
#     from datetime import datetime, timezone, timedelta
#     rk_timezone = timezone(timedelta(hours=5))
#     now = datetime.now(rk_timezone)
#     current_date = now.strftime("%Y-%m-%d")
#     current_time = now.strftime("%H:%M")

#     modified = False
#     for item in content:
#         if item.get("type") == "text":
#             original_text = item.get("text", "")
#             item["text"] = f"Дата и время: {current_date} - {current_time}.\n\nСообщение от пользователя: {original_text}"
#             modified = True
#             break
#     if not modified:
#         content.insert(0, {"type": "text", "text": f"Сегодня {current_date}, текущее время {current_time}."})
        
#     texts = [item["text"] for item in content if item.get("type") == "text"]
#     prompt = "\n".join(texts).strip()
#     logging.info(f"[bot_id={bot_id} user_id={user_id}] Callback: получен пакет: {content}")

#     ai_consultant = AI_consultant(bot_id, access_token, user_id, crm="pasiflora")
#     response = await ai_consultant.dispatch_user_message(prompt)
#     return response




import time
import asyncio
import logging
from collections import deque
from functools import wraps
from typing import Any, Dict, List, Optional

from tenacity import retry, wait_exponential, stop_after_attempt
from src.modules.bot.utils.process_user_image import url_image
from src.modules.bot.AI_Consultant.AI_consultant import AI_consultant
from src.modules.connections.instagram.fetch_instagram_conversations import get_user_message_by_id

# Тип для пакета пользователя
UserBatch = Dict[str, Any]
UserBatchesDict = Dict[str, Dict[str, Any]]

# Декоратор для retry
def with_retry(func):
    """
    Фабрика-декоратор для асинхронных функций с параметрами retry.
    """
    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3)
    )
    @wraps(func)
    async def wrapper(*args, **kwargs):
        return await func(*args, **kwargs)
    return wrapper

get_processed_message_with_retry = with_retry(get_user_message_by_id)
get_image_url_with_retry = with_retry(url_image)

class UserMessageHandler:
    def __init__(
        self,
        bot_id: str,
        process_callback: Optional[Any] = None,
        access_token: str = None,
        cleanup_timeout: int = 2 * 60,
        debounce_timeout: int = 3
    ) -> None:
        self.bot_id: str = bot_id
        self.access_token = access_token
        self.process_callback = process_callback
        self.cleanup_timeout = cleanup_timeout
        self.batch_timeout = debounce_timeout

        self.user_batches: UserBatchesDict = {}
        self.last_activity: Dict[str, float] = {}

        self.lock = asyncio.Lock()
        self.condition = asyncio.Condition(self.lock)

    async def start(self) -> None:
        self.processor_task = asyncio.create_task(self._process_batches())
        logging.info("Запущен фоновой процесс обработки пакетов.")

    async def stop(self) -> None:
        if hasattr(self, 'processor_task') and self.processor_task:
            self.processor_task.cancel()
            try:
                await self.processor_task
            except asyncio.CancelledError:
                logging.info("Фоновая задача успешно отменена.")

    async def _start_new_batch(self, user_id: str) -> None:
        batch: UserBatch = {"messages": [], "images": []}
        if user_id not in self.user_batches:
            self.user_batches[user_id] = {"current_batch": None, "batch_queue": deque(), "batch_start": None}
        self.user_batches[user_id]["current_batch"] = batch
        self.user_batches[user_id]["batch_start"] = time.time()
        self.last_activity[user_id] = time.time()
        logging.debug(f"[{user_id}] Начат новый пакет.")

    async def _finalize_batch(self, user_id: str) -> None:
        async with self.lock:
            user_data = self.user_batches.get(user_id)
            if not user_data or not user_data.get("current_batch"):
                return
            batch = user_data["current_batch"]
            if batch["messages"] or batch["images"]:
                user_data["batch_queue"].append(batch)
                self.condition.notify_all()
                logging.debug(f"[{user_id}] Пакет завершён и добавлен в очередь.")
            user_data["current_batch"] = None
            user_data["batch_start"] = None

    async def add_message(
        self,
        user_id: str,
        user_text_message: Optional[str] = None,
        user_audio_transcription: Optional[str] = None,
        user_url_image: Optional[str] = None,
        user_url_share: Optional[str] = None,
        user_url_story: Optional[str] = None,
        user_message_id: Optional[str] = None
    ) -> None:
        if not user_id:
            logging.error("add_message: получили пустой user_id!")
            return

        async with self.lock:
            # Инициализация пакета при необходимости
            if user_id not in self.user_batches or self.user_batches[user_id]["current_batch"] is None:
                await self._start_new_batch(user_id)

            # Сброс debounce-таймера (обновляем batch_start)
            self.user_batches[user_id]["batch_start"] = time.time()
            self.last_activity[user_id] = time.time()

            current_batch = self.user_batches[user_id]["current_batch"]

            if user_text_message:
                current_batch["messages"].append(user_text_message)

            if user_audio_transcription:
                current_batch["messages"].append(user_audio_transcription)

            if user_message_id:
                try:
                    processed = await get_processed_message_with_retry(self.access_token, user_id, user_message_id)
                    if processed:
                        current_batch["messages"].append(
                            f"Твое предыдущее сообщение: {processed}"
                        )
                except Exception as e:
                    logging.error(f"[{user_id}] Ошибка при получении сообщения по ID: {e}")

            if user_url_image or user_url_share or user_url_story:
                try:
                    img_url = await get_image_url_with_retry(user_id, user_url_image, user_url_share, user_url_story)
                    if img_url:
                        current_batch["images"].append(img_url)
                        logging.info(f"[{user_id}] Добавлено изображение: {img_url}")
                except Exception as e:
                    logging.error(f"[{user_id}] Ошибка при обработке изображения: {e}")

    def get_combined_content(self, batch: UserBatch) -> List[Dict[str, Any]]:
        combined_text = " | ".join(batch["messages"])
        content: List[Dict[str, Any]] = []
        if combined_text:
            content.append({"type": "text", "text": combined_text})
        for url in batch["images"]:
            content.append({"type": "image_url", "image_url": {"url": url}})
        return content

    async def get_next_batch(self, user_id: str) -> Optional[UserBatch]:
        async with self.lock:
            user_data = self.user_batches.get(user_id)
            if user_data and user_data["batch_queue"]:
                return user_data["batch_queue"].popleft()
            return None

    async def send_message_to_assistant(self, user_id: str, timeout: Optional[int] = None) -> Optional[List[Dict[str, Any]]]:
        start = time.time()
        batch = await self.get_next_batch(user_id)
        async with self.condition:
            while not batch:
                if timeout and time.time() - start >= timeout:
                    break
                try:
                    await asyncio.wait_for(self.condition.wait(), timeout=timeout)
                except asyncio.TimeoutError:
                    break
                batch = await self.get_next_batch(user_id)

        if not batch:
            return None
        return self.get_combined_content(batch)

    async def _process_batches(self) -> None:
        try:
            while True:
                now = time.time()
                tasks_to_dispatch: List[tuple[str, UserBatch]] = []

                async with self.lock:
                    # Завершаем все пакеты, срок которых истёк
                    for uid, data in list(self.user_batches.items()):
                        start = data.get("batch_start")
                        if data["current_batch"] and start and now - start >= self.batch_timeout:
                            await self._finalize_batch(uid)

                    # Собираем готовые пакеты
                    for uid, data in self.user_batches.items():
                        while data["batch_queue"]:
                            tasks_to_dispatch.append((uid, data["batch_queue"].popleft()))

                    # Очистка неактивных пользователей
                    to_delete = [uid for uid, ts in self.last_activity.items() if now - ts > self.cleanup_timeout]
                    for uid in to_delete:
                        if uid in self.user_batches and not self.user_batches[uid]["current_batch"] and not self.user_batches[uid]["batch_queue"]:
                            del self.user_batches[uid]
                            del self.last_activity[uid]
                    if to_delete:
                        logging.info(f"Очистка пользователей из памяти: {to_delete}")

                # Отправляем на обработку
                for uid, batch in tasks_to_dispatch:
                    content = self.get_combined_content(batch)
                    if self.process_callback:
                        asyncio.create_task(self.process_callback(self.access_token, self.bot_id, uid, content))
                    else:
                        logging.info(f"[{uid}] Нет callback для обработки пакета.")

                await asyncio.sleep(1)
        except asyncio.CancelledError:
            logging.info("Фоновая задача _process_batches отменена.")
            raise

    async def flush_all(self) -> None:
        async with self.lock:
            for uid, data in self.user_batches.items():
                if data["current_batch"]:
                    await self._finalize_batch(uid)
            self.condition.notify_all()
        logging.info("Все активные пакеты завершены (flush_all).")

    async def wait_for_all_batches(self, timeout: int = 60) -> None:
        start = time.time()
        while time.time() - start < timeout:
            async with self.lock:
                pending = any(
                    data["current_batch"] or data["batch_queue"]
                    for data in self.user_batches.values()
                )
            if not pending:
                logging.info("Все пакеты обработаны.")
                return
            await asyncio.sleep(1)

# Пример process_callback
async def process_callback(access_token: str, bot_id: str, user_id: str, content: List[Dict[str, Any]]) -> Any:
    from datetime import datetime, timezone, timedelta
    rk_timezone = timezone(timedelta(hours=5))
    now = datetime.now(rk_timezone)
    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")

    # Добавляем дату/время в первый текстовый элемент
    modified = False
    for item in content:
        if item.get("type") == "text":
            item["text"] = f"Дата и время: {current_date} - {current_time}.\n\nСообщение от пользователя: {item['text']}"
            modified = True
            break
    if not modified:
        content.insert(0, {"type": "text", "text": f"Сегодня {current_date}, текущее время {current_time}."})

    prompt = "\n".join(item["text"] for item in content if item.get("type") == "text")
    ai = AI_consultant(bot_id, access_token, user_id, crm="pasiflora")
    return await ai.dispatch_user_message(prompt)
