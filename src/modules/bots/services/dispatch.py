import json
import time
import logging
import asyncio
from uuid import UUID
from typing import Any, List
from collections import OrderedDict

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.bots.agent import AI_consultant
from src.modules.bots.assistant.agent import AI_assistant
from src.modules.bots.foryouflowers.agent import AI_foryouflowers
from src.modules.auth.whatsapp.whatsapp import send_whatsapp_message
from src.modules.auth.waba.waba_send_message import send_waba_message
from src.modules.bots.a_fasad_07.agent import AI_consultant_a_fasad_07
from src.modules.clients.web.controllers.metrics import AI_INVOKE_TIMEOUTS
from src.modules.clients.chat.controllers.conn_manager import WSCONN_BUSINESS
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.bots.handler.handler_agent_response import assistant_response_handler

async def insert_bot_customers(
    business_id: str | UUID,
    business_name: str,
    agent_id: str | UUID,
    thread_id: str | UUID,
    customer_id: str, 
    assistant_response: dict
):
    try:
        assistant_response_json = json.dumps(assistant_response, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                business_id, business_name, agent_id, thread_id, customer_id, assistant_response
            ) VALUES ($1, $2, $3, $4, $5, $6::jsonb)
            ON CONFLICT (business_id, agent_id, thread_id)
            DO UPDATE
                SET business_name = EXCLUDED.business_name,
                    agent_id = EXCLUDED.agent_id,
                    thread_id = EXCLUDED.thread_id,
                    assistant_response = EXCLUDED.assistant_response,
                    updated_at = CURRENT_TIMESTAMP
        ''', params=(business_id, business_name, agent_id, thread_id, customer_id, assistant_response_json))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")


class Dispatch():
    def __init__(self,
        business_id: str | UUID,
        business_name: str,
        agent_id: str = None,
        agent_name: str = None,
        access_token: str = None, 
        channel: str = None, 
        manager: str = None, 
        customer_name: str = None, 
        phone_number_id: str = None,
        crm: str = None, 
        max_agents: int = 1000,
        cleanup_interval: int = 1800,
        test_mode: bool = False
    ):
        self.business_id = business_id
        self.business_name = business_name
        self.agent_id = agent_id
        self.access_token = access_token
        self.crm = crm
        self.channel = channel
        self.manager = manager
        self.customer_name = customer_name
        self.agent_name = agent_name
        self.phone_number_id = phone_number_id

        # Кэш агентов по customer_id
        self._agents: OrderedDict[str, Any] = OrderedDict()
        self._last_used = {}
        self.max_agents = max_agents
        self._agents_lock = asyncio.Lock()
        self.cleanup_interval = cleanup_interval

        self.test_mode = test_mode

    async def cleanup_agents(self):
        while True:
            await asyncio.sleep(60)
            current_time = time.time()
            to_remove = [
                cid for cid, last in self._last_used.items()
                if current_time - last > self.cleanup_interval
            ]
            for cid in to_remove:
                del self._agents[cid]
                del self._last_used[cid]
                logging.info(f"Удалён агент для {cid} из-за неактивности")


    async def _get_agent(self, customer_id: str):
        """Возвращает существующего агента из кэша 
        или создаёт новый для customer_id.
        """
        self._last_used[customer_id] = time.time()
        async with self._agents_lock:
            if customer_id in self._agents:
                self._agents.move_to_end(customer_id)
                self._last_used[customer_id] = time.time()
                logging.info(f"Используется кешированный агент для {customer_id}, id={id(self._agents[customer_id])}")
                return self._agents[customer_id]

            # Если кэш переполнен - выпиливаем LRU
            if len(self._agents) >= self.max_agents:
                evicted_cid, evicted_agent = self._agents.popitem(last=False)
                self._last_used.pop(evicted_cid, None)
                logging.info(f"LRU eviction: removed agent for {evicted_cid} id={id(evicted_agent)}")

                try:
                    # Попробуем корректно остановить эвиктнутый агент в фоне
                    loop = asyncio.get_running_loop()

                    # Если agent.stop возвращает coroutine - запустим её
                    stop_coro = None
                    for name in ("stop", "shutdown", "close"):
                        if hasattr(evicted_agent, name):
                            maybe = getattr(evicted_agent, name)
                            if asyncio.iscoroutinefunction(maybe):
                                stop_coro = maybe()
                                break
                            else:
                                try:
                                    maybe()
                                except Exception:
                                    logging.exception("Error while closing evicted agent sync")
                                stop_coro = None
                                break
                    if stop_coro:
                        loop.create_task(stop_coro)
                except Exception:
                    logging.exception("Failed to schedule evicted agent cleanup")

            logging.info(f"\n=== [_get_agent] {self.agent_name}: {self.agent_id} ===\n")

            # Создаём новый агент и кладём в OrderedDict
            if self.agent_name == "AI_assistant":
                agent = AI_assistant(
                    self.agent_id,
                    self.access_token,
                    customer_id,
                    self.channel,
                    self.customer_name
                )
            elif self.agent_name == "foryouflowers":
                agent = AI_foryouflowers(
                    self.agent_id,
                    self.access_token,
                    customer_id,
                    self.channel,
                    self.customer_name
                )
            elif self.agent_name == "AI_consultant_a_fasad_07":
                agent = AI_consultant_a_fasad_07(
                    self.agent_id,
                    self.access_token,
                    customer_id,
                    self.channel,
                    self.customer_name
                )
            else:
                agent = AI_consultant(
                    agent_id = self.agent_id,
                    access_token = self.access_token,
                    customer_id = customer_id,
                    crm = self.crm,
                    channel = self.channel,
                    customer_name = self.customer_name,
                    business_id = str(self.business_id)
                )
            self._agents[customer_id] = agent
            self._last_used[customer_id] = time.time()
            logging.info(f"Создан новый агент для {customer_id}, id={id(agent)} - agents_in_cache={len(self._agents)}")
            
            return agent
    

    async def dispatch_user_message(self, 
        thread_id: str | UUID, 
        customer_id: str, 
        content: str, 
        images: List[str] = None, 
        files: List[str] = None
    ):
        """Отправляет ответ AI-агента пользователю
        session_id определяет, какой экземпляр агента использовать.
        """
        # Создаем или получаем агента из кэша
        ai = await self._get_agent(customer_id)
        logging.info(f"Всего агентов в кеше: {len(self._agents)}")

        # Инициализируем агента, если он еще не готов
        if isinstance(ai, AI_consultant) and not ai._initialized:
            await ai.agents_setup()

        try:
            # Вызываем нужный метод агента
            if self.agent_name == "AI_assistant":
                assistant_response = await asyncio.wait_for(
                    ai.invoke(
                        user_message = content, 
                        session_id = customer_id
                    ), timeout=60
                )
            else:
                assistant_response = await asyncio.wait_for(
                    ai.invoke_for_user(
                        user_message = content,
                        business_id = self.business_id,
                        business_name = self.business_name,
                        agent_id = self.agent_id,
                        thread_id = thread_id,
                        customer_id = customer_id, 
                        attachments = images, 
                        files_meta = files
                    ), timeout=60
                )
        except asyncio.TimeoutError:
            logging.error("AI invoke timed out for agent=%s customer=%s", self.agent_id, customer_id)
            try:
                AI_INVOKE_TIMEOUTS.inc()
            except Exception:
                logging.exception("Failed to inc AI_INVOKE_TIMEOUTS")
            try:
                # Отправим пользователю дружелюбный fallback
                fallback_text = "Извините, временные проблемы с ассистентом - попробуйте чуть позже."
                if self.channel == "ws" and self.manager:
                    await self.manager.send_agent_message(
                        access_token = self.access_token,
                        customer_id = customer_id,
                        assistant_text = fallback_text,
                        assistant_image = None
                    )
            except Exception:
                logging.exception("Failed to send fallback message after timeout")
            raise
        except Exception as e:
            logging.exception("Error invoking agent for customer %s: %s", customer_id, e)
            raise

        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        # Обработка ответа AI-агента
        assistant_messages = await assistant_response_handler.process_and_split_block_response(assistant_response, max_length=999)
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        # Отправка с попытками
        for assistant_message in assistant_messages:
            RETRIES = 0
            MAX_RETRIES = 3
            while RETRIES < MAX_RETRIES:
                try:
                    image_request = ""
                    # image_request = process_user_message(assistant_message["text_response"])
                    # if not isinstance(assistant_message["text_response"], str):
                    #     logging.error(f"Некорректный формат ответа: {assistant_message}")
                    #     raise ValueError("Ответ ассистента должен быть строкой")
                    media_url = assistant_message.get("image_response") or image_request
                    
                    response_text = assistant_message["text_response"]

                    is_test = getattr(self, "test_mode", False)

                    # Подготовка attachments / images
                    assistant_images = []
                    img = assistant_message.get("image_response") or image_request
                    if img:
                        assistant_images = [img] if isinstance(img, str) else list(img)

                    # Отправка в WebSocket
                    if self.channel in ("ws", "ws_test"):
                        try:
                            await self.manager.send_agent_message(
                                access_token = self.access_token, 
                                customer_id = self.agent_id,
                                assistant_text = response_text, 
                                assistant_image = assistant_images
                            )

                            if not is_test:
                                await insert_bot_customers(
                                    business_id = self.business_id,
                                    business_name = self.business_name,
                                    agent_id = self.agent_id, 
                                    thread_id = thread_id, 
                                    customer_id = str(customer_id), 
                                    assistant_response = response_text or attachments
                                )
                                await bot_db.insert_bot_customer_messages(
                                    business_id = self.business_id,
                                    business_name = self.business_name,
                                    agent_id = self.agent_id,
                                    thread_id = thread_id,
                                    customer_id = str(customer_id),
                                    assistant_response = {"role": "assistant", "content": response_text or attachments},
                                    business_response = None
                                )
                            else:
                                try:
                                    if hasattr(self.manager, "append_to_buffer"):
                                        self.manager.append_to_buffer(self.agent_id, role="assistant", message={"text_response": response_text, "attachments": assistant_images})
                                except Exception:
                                    logging.exception("Не удалось добавить assistant_message в тестовый буфер")
                            break
                        except Exception:
                            logging.exception("Dispatch: manager.send_agent_message failed for %s", customer_id)

                    # Отправка в Instagram
                    if self.channel == "instagram":
                        images = []
                        if assistant_message.get("image_response"):
                            images.append(assistant_message["image_response"])
                        if image_request:
                            images.append(image_request)
                        await send_message_user(
                            access_token = self.access_token, 
                            user_id = customer_id, 
                            assistant_text = response_text, 
                            assistant_images = images
                            # assistant_message.get("image_response") or image_request
                        )

                    # Отправка в WABA
                    elif self.channel == "whatsapp_business_account":
                        if media_url:
                            await send_waba_message(
                                access_token = self.access_token,
                                phone_number_id = self.phone_number_id,
                                recipient = customer_id,
                                image_url = media_url,
                                caption = response_text
                            )
                        else:
                            await send_waba_message(
                                access_token = self.access_token,
                                phone_number_id = self.phone_number_id,
                                recipient = customer_id,
                                text = response_text
                            )

                    # Отправка в WhatsApp
                    elif self.channel == "whatsapp":
                        attachments = []
                        if response_text:
                            await send_whatsapp_message(
                                user_id = str(self.business_id),
                                number = customer_id,
                                message = response_text,
                                image_url = media_url,
                            )
                        else:
                            sent_caption = False
                            for attachment in attachments:
                                url = attachment.get("url")
                                typ = attachment.get("type")
                                filename = attachment.get("name")
                                if not url:
                                    logging.warning("attachment without url, skip")
                                    valid_attachments = [a for a in attachments if isinstance(a, dict) and a.get("url")]
                                    if not valid_attachments and not response_text:
                                        await WSCONN_BUSINESS.send_personal_message({"error":"Нет валидных вложений/сообщения"}, self.business_id)
                                        continue
                                    
                                caption = response_text if (response_text and not sent_caption) else None
                                try:
                                    await send_whatsapp_message(
                                        user_id = str(self.business_id),
                                        number = customer_id,
                                        message = caption,
                                        image_url = url,
                                        media_type = typ,
                                        filename = filename
                                    )
                                    if caption:
                                        sent_caption = True
                                except Exception:
                                    logging.exception(f"Failed sending attachment {url} to {customer_id}")
                    
                    attachments = []
                    if media_url:
                        attachments.append(media_url)

                    # Отправляем в чат через WebSocket
                    message_data = {
                        "type": "ai_response",
                        "customer_id": str(customer_id),
                        "message": {
                            "role": "assistant",
                            "text_response": response_text,
                            "attachments": attachments
                        }
                    }
                    try:
                        await WSCONN_BUSINESS.send_personal_message(message_data, self.business_id)
                    except Exception:
                        logging.exception("Ошибка при отправке подтверждения агенту")

                    # Сохраняем в БД
                    await insert_bot_customers(
                        business_id = self.business_id, 
                        business_name = self.business_name,
                        agent_id = self.agent_id, 
                        thread_id = thread_id, 
                        customer_id = customer_id, 
                        assistant_response = assistant_message["text_response"] or attachments
                    )
                    await bot_db.insert_bot_customer_messages(
                        business_id = self.business_id,
                        business_name = self.business_name,
                        agent_id = self.agent_id,
                        thread_id = thread_id,
                        customer_id = customer_id,
                        assistant_response = {"role": "assistant", "content": assistant_message["text_response"] or attachments},
                        business_response = None
                    )
                    try:
                        # Помечаем сообщение как прочитанное
                        await db_conn.execute_query('''
                            INSERT INTO bots.bot_customers (
                                business_id, customer_id, last_read_at, created_at, updated_at
                            ) VALUES ($1::uuid, $2::text, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                            ON CONFLICT (business_id, agent_id, thread_id)
                            DO UPDATE 
                                SET last_read_at = CURRENT_TIMESTAMP, 
                                    updated_at = CURRENT_TIMESTAMP
                        ''', params=(self.business_id, str(customer_id)))
                    except Exception:
                        logging.exception("[dispatch] failed to upsert last_read_at after assistant response")

                    try:
                        await WSCONN_BUSINESS.send_personal_message({
                            "type":"mark_read",
                            "customer_id": str(customer_id),
                            "thread_id": str(thread_id)
                        }, self.business_id)
                    except Exception:
                        logging.exception("[dispatch] failed to send mark_read ws event")

                    logging.info(f"Отправка сообщения пользователю {customer_id}: {assistant_message}\n")
                    break
                except Exception as e:
                    RETRIES += 1
                    logging.warning(f"Попытка {RETRIES} для {customer_id}: {e}")
                    if RETRIES == MAX_RETRIES:
                        logging.error(f"Не удалось отправить сообщение после {MAX_RETRIES} попыток: {e}")
                        raise
                    await asyncio.sleep(1)

        return assistant_response

