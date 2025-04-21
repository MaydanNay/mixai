import json
import logging
import asyncio
from agents import Agent, Runner

from src.modules.bot.hooks.basic_hook import Hook
from src.modules.bot.AI_Consultant.agents import OpenAIAgents
from src.modules.bot.utils.image_processing import process_user_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.bot.services.assistant_response_handler import assistant_response_handler
from src.modules.bot.AI_Consultant.run_instructions import BUSINESS_INFO, SYSTEM_INSTRUCTIONS_EN

class AI_consultant(OpenAIAgents):
    def __init__(self, bot_id: str, access_token: str, customer_id: str, crm: str = None, tools: list = None) -> None:
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id, tools=tools)

        # Инициализируем свои атрибуты
        self.crm = crm

        # Создаем объект памяти для агента с учетом bot_id и customer_id
        self.thread_ids = {}

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name="AI-консультант",
            instructions= f"""{BUSINESS_INFO}
                {SYSTEM_INSTRUCTIONS_EN}
            """,
            model="gpt-4.1-nano",
            mcp_servers=[self.mcp_server_pasiflora],
            handoffs=[self.ru_agent, self.kz_agent, self.product_agent, self.order_agent],
            hooks = Hook()
        )

    async def AIConsultant(self, user_message: str) -> str:
        """
        Основной обработчик AI-консультанта
        """
        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"customer_id": self.customer_id}
        )

        # Извлекаем JSON-строку
        json_str = tool_result.content[0].text

        # Преобразуем в список
        history = json.loads(json_str)

        # # Преобразуем историю в список сообщений
        # messages = []
        # for record in history:
        #     try:
        #         customer_msg = json.loads(record['customer_message'])
        #         assistant_msg = json.loads(record['assistant_response'])
        #     except json.JSONDecodeError as e:
        #         logging.error(f"Ошибка парсинга JSON: {e}")
        #         continue
        #     messages.append(customer_msg)
        #     messages.append(assistant_msg)

        messages = []
        for record in history:
            try:
                # unpack tuple/list: пропускаем id и customer_id
                _, _, cust_json, asst_json = record
                customer_msg = json.loads(cust_json)
                assistant_msg = json.loads(asst_json)
            except (ValueError, IndexError, json.JSONDecodeError) as e:
                logging.error(f"Ошибка при обработке записи памяти: {e}")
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
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

        # Сохраняем историю диалога
        await self.mcp_memory.call_tool(
            "save_memory", {
                "customer_id": self.customer_id, 
                "user_message": user_message, 
                "assistant_message": result.final_output
            }
        )
        return result.final_output


    async def dispatch_user_message(self, content: str, timeout: int = 60) -> str:
        """
        Отправляет сообщение пользователю
        """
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

        return assistant_response