import json
import time
import uuid
import logging
import asyncio
from agents import Agent, Runner

# from src.modules.bot.json.tools_config import Tools
from src.modules.bot.AI_Consultant.memory_context import MemoryContext
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.bot.AI_Consultant.run_instructions import LAUNCH_INSTRUCTIONS
from src.modules.connections.instagram.send_message_instagram import send_message_user
from src.modules.bot.services.assistant_response_handler import assistant_response_handler
# from src.modules.bot.server.util import mcp_server
from src.modules.bot.server.mcp_pasiflora import ToolsMCPServer

class AI_consultant():
    def __init__(self, bot_id: str, access_token: str, customer_id: str, crm: str) -> None:
        self.bot_id = bot_id
        self.customer_id = customer_id
        self.access_token = access_token
        # self.tools_instance = Tools(bot_id, access_token, customer_id, crm)
        # tools = self.tools_instance.tools
        self.instructions = LAUNCH_INSTRUCTIONS

        # Создаем объект памяти для агента с учетом bot_id и customer_id
        self.memory = MemoryContext(bot_id=self.bot_id, customer_id=self.customer_id)
        self.thread_ids = {}

        # Создаём MCP сервер для этого экземпляра
        self.mcp_server = ToolsMCPServer(
            bot_id=self.bot_id,
            access_token=self.access_token,
            customer_id=self.customer_id
        )
        
    async def AIConsultant(self, user_message: str) -> str:
        """Основной обработчик AI-консультанта"""
        agent = Agent[MemoryContext](
            name="AI-консультант",
            instructions= f"""
                Перед ответом на сообщение пользователя проанализируй историю диалога
                Избегай повторений
                Если диалог пуст, значит пока у вас диалога с пользователем не было
                {self.instructions}
            """,
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_server],
        )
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
        result = await Runner.run(agent, input=input_messages)

        # Сохраняем историю диалога
        await self.memory.save_memory(user_message, result.final_output)
        return result.final_output


    async def dispatch_user_message(self, content: str, timeout: int = 60) -> str:
        """Отправляет сообщение пользователю"""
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