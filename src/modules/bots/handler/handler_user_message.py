import time
import asyncio
import logging
from collections import deque
from tenacity import RetryError
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone, timedelta

from src.database.db_connection import db_conn
from src.modules.bots.services.dispatch import Dispatch
from src.modules.bots.utils.retry import get_processed_message_with_retry

# Тип для пакета пользователя
UserBatch = Dict[str, Any]
UserBatchesDict = Dict[str, Dict[str, Any]]

class UserMessageHandler:
    def __init__(self, 
        agent_id: str, 
        process_callback: Optional[Any] = None, 
        access_token: str = None, 
        cleanup_timeout: int = 2 * 60, 
        channel: str = None, 
        manager: str = None,
        customer_name: str = None,
        agent_name: str = None,
        phone_number_id: str = None
    ) -> None:
        self.agent_id: str = agent_id
        self.access_token = access_token
        self.cleanup_timeout = cleanup_timeout
        self.channel = channel
        self.manager=manager
        self.customer_name=customer_name
        self.agent_name=agent_name
        self.phone_number_id=phone_number_id

        self.dispatcher = Dispatch(
            agent_id=self.agent_id, 
            access_token=self.access_token, 
            crm="Pasiflora",
            channel=self.channel, 
            manager=self.manager, 
            customer_name=self.customer_name, 
            agent_name=self.agent_name, 
            phone_number_id=self.phone_number_id
        )
        asyncio.create_task(self.dispatcher.cleanup_agents())
        
        self.user_batches: UserBatchesDict = {}
        self.last_activity: Dict[str, float] = {}

        self.lock = asyncio.Lock()
        self.condition = asyncio.Condition(self.lock)

        self.batch_timeout = 5
        self.process_callback = process_callback
        self.processor_task: Optional[asyncio.Task] = None
        self.semaphore = asyncio.Semaphore(10)


    def is_active(self) -> bool:
        return self.processor_task is not None and not self.processor_task.done()


    async def process_batch(self, user_id, batch):
        async with self.semaphore:
            start_time = time.time()
            try:
                content = self.get_combined_content(batch)
                if self.process_callback:
                    # asyncio.create_task(self.process_callback(
                    await self.process_callback(
                        self.dispatcher, 
                        self.access_token, 
                        self.agent_id, 
                        user_id, 
                        content, 
                        self.channel, 
                        self.manager, 
                        self.customer_name, 
                        self.agent_name, 
                        self.phone_number_id
                    )
                else:
                    logging.info(f"[{user_id}] Нет callback для обработки пакета.")
            except Exception as e:
                logging.error(f"[{user_id}] Ошибка обработки пакета: {e}")
            finally:
                end_time = time.time()
                logging.info(f"Обработка пакета для {user_id} заняла {end_time - start_time:.2f} секунд")


    async def start(self) -> None:
        self.processor_task = asyncio.create_task(self._process_batches())


    async def stop(self) -> None:
        if self.processor_task:
            self.processor_task.cancel()
            try:
                await self.processor_task
            except asyncio.CancelledError:
                logging.info("Фоновая задача успешно отменена.")


    async def _start_new_batch(self, user_id: str) -> None:
        if user_id not in self.user_batches:
            self.user_batches[user_id] = {"current_batch": None, "batch_queue": deque(), "batch_start": None}

        batch: UserBatch = {"messages": [], "images": [], "files": []}
        self.user_batches[user_id]["current_batch"] = batch
        self.user_batches[user_id]["batch_start"] = time.time()
        self.last_activity[user_id] = time.time()


    async def _finalize_batch(self, user_id: str) -> None:
        user_data = self.user_batches.get(user_id)
        if user_data and user_data["current_batch"] is not None:
            batch = user_data["current_batch"]

            if batch["messages"] or batch["images"] or batch.get("files"):
                user_data["batch_queue"].append(batch)
                async with self.condition:
                    self.condition.notify_all()
                logging.info(f"[{user_id}] Пакет завершён и добавлен в очередь.")
            user_data["current_batch"] = None
            user_data["batch_start"] = None


    async def is_manual_response(self, customer_id: str) -> bool:
        rows = await db_conn.execute_query('''
            SELECT manual_response, manual_response_expires_at
            FROM bots.bot_customers
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(self.agent_id, customer_id), fetch=True)
        if not rows:
            return False

        row = rows[0]
        if not row.get("manual_response"):
            return False
    
        expires_at = row.get("manual_response_expires_at")
        if expires_at is None:
            return True

        # Если пришёл naive datetime - сделаем его aware UTC
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        # Если срок истёк - сбросим и вернём False
        if datetime.now(timezone.utc) > expires_at:
            await db_conn.execute_query('''
                UPDATE bots.bot_customers
                SET manual_response = FALSE, manual_response_expires_at = NULL
                WHERE agent_id = $1 AND customer_id = $2
            ''', params=(self.agent_id, customer_id))
            return False
        return True


    async def add_message(self, user_id: str, 
        user_text_message: Optional[str] = None, 
        user_audio_transcription: str = None,
        user_url_image: Optional[List[str]] = None, 
        user_url_share: Optional[str] = None, 
        user_url_story: Optional[str] = None,
        user_url_files: Optional[List[str]] = None,
        user_message_id: Optional[str] = None,
        access_token: str = None
    ) -> None:
        if not user_id:
            logging.error("add_message: получили пустой user_id!")
            return
        
        # Проверяем флаг manual_response
        if await self.is_manual_response(user_id):
            logging.info(f"[{user_id}] Ручной ответ активен, AI обработка пропущена.")
            return

        async with self.lock:
            if user_id not in self.user_batches or self.user_batches[user_id]["current_batch"] is None:
                await self._start_new_batch(user_id)
            current_batch = self.user_batches[user_id]["current_batch"]
            self.last_activity[user_id] = time.time()

            if user_text_message:
                current_batch["messages"].append(user_text_message)
            if user_audio_transcription:
                current_batch["messages"].append(f"Транскрипция аудиосообщения: {user_audio_transcription}")
            if user_url_image:
                current_batch["images"].extend(user_url_image)
            if user_url_share:
                current_batch["images"].extend(user_url_share)
            if user_url_story:
                current_batch["images"].extend(user_url_story)

            if user_url_files:
                if isinstance(user_url_files, list):
                    current_batch["files"].extend(user_url_files)
                    logging.info(f"[{user_id}] add_message: appended files. files_count={len(current_batch['files'])}")

            if user_message_id is not None:
                try:
                    processed_message = await get_processed_message_with_retry(self.access_token, user_id, user_message_id)
                    if processed_message is not None:
                        current_batch["messages"].append(
                            f"[Предыдущее сообщение ассистента, на которое ответил пользователь: {processed_message}]"
                        )
                except RetryError as e:
                    logging.error(f"[{user_id}] Повторные попытки получения сообщения по ID {user_message_id} исчерпаны: {e}")
                except Exception as e:
                    logging.error(f"[{user_id}] Ошибка при получении сообщения по ID {user_message_id}: {e}")


    def get_combined_content(self, batch: UserBatch) -> List[Dict[str, Any]]:
        combined_text = " | ".join(batch["messages"])
        content = [{"type": "text", "text": combined_text}] if combined_text else []
        
        # Обработка изображений
        for image_url in batch["images"]:
            if image_url:
                content.append({"type": "image_url", "image_url": {"url": image_url}})
            else:
                logging.warning(f"[Не удалось] Изображение недоступно по URL: {image_url}")
        
        # Обработка файлов
        for file_url in batch.get("files", []):
            if file_url:
                if isinstance(file_url, dict):
                    url = file_url.get("url")
                    meta = {k: file_url.get(k) for k in ("mime","size","id") if k in file_url}
                    content.append({"type":"file_url","file_url":{"url":url, **meta}})
                else:
                    content.append({"type":"file_url","file_url":{"url":file_url}})

        return content


    async def get_next_batch(self, user_id: str) -> Optional[UserBatch]:
        async with self.lock:
            user_data = self.user_batches.get(user_id)
            if user_data and user_data["batch_queue"]:
                return user_data["batch_queue"].popleft()
            else:
                logging.info(f"[{user_id}] Нет пакетов в очереди.")
                return None


    async def send_message_to_assistant(self, user_id: str, timeout: Optional[int] = None) -> Optional[List[Dict[str, Any]]]:
        start_wait = time.time()
        batch = await self.get_next_batch(user_id)
        async with self.condition:
            while not batch:
                remaining: Optional[float] = None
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

        return self.get_combined_content(batch)


    async def _process_batches(self) -> None:
        try:
            while True:
                current_time = time.time()
                batches_to_process: List[tuple[str, UserBatch]] = []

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
                await asyncio.sleep(1)
                tasks = [self.process_batch(user_id, batch) for user_id, batch in batches_to_process]
                await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logging.info("Фоновая задача _process_batches отменена.")
            raise


    async def flush_all(self) -> None:
        async with self.lock:
            for user_id, user_data in self.user_batches.items():
                if user_data["current_batch"] is not None:
                    await self._finalize_batch(user_id)
            # self.condition.notify(len(self.user_batches))
            async with self.condition:
                self.condition.notify_all()
            logging.info("Все активные пакеты завершены (flush_all).")


    async def wait_for_all_batches(self, timeout: int = 60) -> None:
        start_time = time.time()
        while time.time() - start_time < timeout:
            async with self.lock:
                pending = any(
                    user_data["current_batch"] is not None or user_data["batch_queue"]
                    for user_data in self.user_batches.values())
            if not pending:
                logging.info("Все пакеты обработаны.")
                return
            await asyncio.sleep(1)
        logging.info("Ожидание завершения пакетов завершено по таймауту.")











async def process_callback(
    dispatcher: object,
    access_token: str,
    agent_id: str, 
    user_id: str, 
    content: List[Dict[str, Any]], 
    channel: str, 
    manager: str, 
    customer_name: str, 
    agent_name: str,
    phone_number_id: str,
) -> Any:
    rk_timezone = timezone(timedelta(hours=5))
    now = datetime.now(rk_timezone)
    current_date = now.strftime("%d-%m-%Y")
    current_time = now.strftime("%H:%M")

    modified = False
    for item in content:
        if item.get("type") == "text":
            original_text = item.get("text", "")
            item["text"] = f"[Дата и время: {current_date} - {current_time}] Сообщение от пользователя: {original_text}"
            modified = True
            break
        
    # Если не было ни одного текстового элемента — выходим, ничего не шлём
    if not modified:
        logging.debug(f"[agent_id={agent_id} user_id={user_id}] Текст не найден, вставляем пустую строку.")
        content.insert(0, {"type": "text", "text": f"[Дата и время: {current_date} - {current_time}]"})
    
    # texts = [item["text"] for item in content if item.get("type") == "text"]
    texts = "\n".join([item["text"] for item in content if item.get("type") == "text"]).strip()
    images = [item["image_url"]["url"] for item in content if item.get("type") == "image_url"]
    files  = [item["file_url"]["url"]  for item in content if item.get("type") == "file_url"]

    logging.info(f"[agent_id={agent_id} user_id={user_id}] Callback: получен пакет: {content}")
    
    # response = asyncio.create_task(dispatcher.dispatch_user_message(user_id, prompt, images))
    return await dispatcher.dispatch_user_message(user_id, texts, images=images, files=files)