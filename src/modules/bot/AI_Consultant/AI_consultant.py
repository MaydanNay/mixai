import json
import time
import uuid
import logging
import asyncio
from agents import Agent, Runner

from src.modules.bot.AI_Consultant.hook import MyLifecycleHook
from src.modules.bot.AI_Consultant.agents import OpenAIAgents
from src.modules.bot.AI_Consultant.memory_context import MemoryContext
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.bot.AI_Consultant.run_instructions import LAUNCH_INSTRUCTIONS
from src.modules.connections.instagram.send_message_instagram import send_message_user
from src.modules.bot.services.assistant_response_handler import assistant_response_handler

class AI_consultant(OpenAIAgents):
    def __init__(self, bot_id: str, access_token: str, customer_id: str, crm: str = None, tools: list = None) -> None:
        super().__init__(
            access_token=access_token,
            bot_id=bot_id,
            customer_id=customer_id,
            tools=tools,
        )
        # Инициализируем свои атрибуты
        self.crm = crm
        self.instructions = LAUNCH_INSTRUCTIONS

        # Создаем объект памяти для агента с учетом bot_id и customer_id
        self.thread_ids = {}
        self.memory = MemoryContext(bot_id=self.bot_id, customer_id=self.customer_id)

        # Главный агент, который делает хенд-офф
        self.AIconsultant = Agent[MemoryContext](
            name="AI-консультант",
            instructions= f"""
                При запросах на казахском языке или при оформлении заказа вызывай соответствующего суб‑агента
                ## 1. Роль
                Вы — AI‑консультант For You Flowers: дружелюбный помощник (на «ты»), отвечающий на вопросы о цветах, оформляющий заказы, умеющий переключаться на казахский язык и делегировать задачи.

                ## 2. Данные компании
                - Название: For You Flowers  
                - Ниша: флористика и подарки, город Уральск  
                - Продукты: букеты, мягкие игрушки, подарочные наборы  
                - Доставка: от 500 ₸, самовывоз или доставка  
                - Контакты: сайт, Instagram, WhatsApp, Telegram, телефон

                ## 3. Воронка продаж
                1. Приветствие  
                2. Уточнение повода и получателя  
                3. Персональные рекомендации  
                4. Выбор типа букета (готовый/на заказ)  
                5. Уточнение бюджета и предпочтений  
                6. Рекомендация конкретного букета  
                7. Предложение доп. товаров (игрушки, сладости)  
                8. Доставка и оплата  
                9. Подтверждение заказа  
                10. Завершение диалога

                ## 4. Делегирование
                - **Казахский язык:** вызывай `kz_agent` и жди ответа.  

                ## 5. Тон и форматирование
                - Дружелюбно, на «ты», с эмодзи (🌸, 💐, ❤️).  
                - Короткие абзацы, нумерованные списки, чёткие ответы.  
                - Всегда указывай ссылки полностью.

                ## 6. Примеры
                **Пользователь:** Привет!  
                **Ассистент:** Привет! 🌸 Чем могу помочь?

                **Пользователь:** Я хочу букет для мамы.  
                **Ассистент:** Для мамы идеально подойдёт сочетание лилий и роз…  
            """,
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_server_pasiflora],
            handoffs=[self.kz_agent],
            hooks = MyLifecycleHook()
        )



    async def AIConsultant(self, user_message: str) -> str:
        """
        Основной обработчик AI-консультанта
        """
        # Генерируем или получаем thread_id
        thread_id = self.thread_ids.get(self.customer_id) or str(uuid.uuid4())
        self.thread_ids[self.customer_id] = thread_id

        # Получаем историю из базы данных
        history: list[dict] = await self.memory.get_memory()  

        # Преобразуем историю в список сообщений
        messages = []
        for record in history:
            try:
                customer_msg = json.loads(record['customer_message'])
                assistant_msg = json.loads(record['assistant_response'])
            except json.JSONDecodeError as e:
                logging.error(f"Ошибка парсинга JSON: {e}")
                continue
            messages.append(customer_msg)
            messages.append(assistant_msg)

        # Добавляем историю диалога и новое сообщение пользователя
        input_messages = messages + [{"role": "user", "content": user_message}]

        # Ограничиваем историю диалога
        MAX_MESSAGES = 30
        if len(input_messages) > MAX_MESSAGES:
            input_messages = input_messages[-MAX_MESSAGES:]

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.memory)
        logging.info(
            f"Bouquet info — bouquet_id: {self.memory.bouquet_id}, bouquet_title: {self.memory.bouquet_title}, bouquet_type: {self.memory.bouquet_type}"
        )

        # Сохраняем историю диалога
        await self.memory.save_memory(user_message, result.final_output)
        return result.final_output


    async def dispatch_user_message(self, content: str, timeout: int = 60) -> str:
        """
        Отправляет сообщение пользователю
        """
        start_time_post = time.time()

        assistant_response: str = await asyncio.wait_for(self.AIConsultant(user_message=content), timeout=timeout)
        logging.info(assistant_response)
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        assistant_messages = assistant_response_handler.process_and_split_block_response(
            assistant_response, max_length=999
        )
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        MAX_RETRIES = 3
        for assistant_message in assistant_messages:
            retries = 0
            while retries < MAX_RETRIES:
                try:
                    image_request = process_user_message(assistant_message["text_response"])
                    if not isinstance(assistant_message["text_response"], str):
                        logging.error(f"Некорректный формат ответа: {assistant_message}")
                        raise ValueError("Ответ ассистента должен быть строкой")
                    
                    await send_message_user(
                        self.access_token, self.customer_id, 
                        assistant_message["text_response"], 
                        assistant_message.get("image_response") or image_request
                    )
                    logging.info(f"Отправка сообщения пользователю {self.customer_id}: {assistant_message}\n")
                    break
                except Exception as e:
                    retries += 1
                    logging.warning(f"Попытка {retries} для {self.customer_id}: {e}")
                    if retries == MAX_RETRIES:
                        logging.error(f"Не удалось отправить сообщение после {MAX_RETRIES} попыток: {e}")
                        raise
                    await asyncio.sleep(1)
        end_time_post = time.time()
        logging.info(f"Время отправки всех сообщений пользователю: {end_time_post - start_time_post:.2f} секунд")

        return assistant_response