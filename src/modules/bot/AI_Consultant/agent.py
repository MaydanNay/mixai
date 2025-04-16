import json
import uuid
import logging
from dataclasses import dataclass
from agents import Agent, ModelSettings, RunContextWrapper, Runner, function_tool, trace

from src.modules.bot.json.tools_config import Tools
from src.modules.bot.AI_Consultant.memory_context import MemoryContext
from src.modules.bot.AI_Consultant.run_instructions import LAUNCH_INSTRUCTIONS

class AIConsultant():
    def __init__(self, bot_id: str=None, customer_id: str=None, tools: list=None, user_message: str=None) -> None:
        self.bot_id = bot_id
        self.customer_id = customer_id
        self.instructions: str = LAUNCH_INSTRUCTIONS
        self.tools: list = tools
        self.user_message: str = user_message

        # Создаем объект памяти для агента с учетом bot_id и customer_id
        self.memory = MemoryContext(bot_id=self.bot_id, customer_id=self.customer_id)
        self.thread_ids = {}

    async def language_agent(self, user_message: str) -> str:
        """
        Создаём агентов для каждого языка
        """
        kz_agent = Agent(
            name="Агент казахского языка",
            instructions="Ты должен отвечать на сообщения пользователя строго на казахском языке",
            model="gpt-4.1-nano"
        )

        en_agent = Agent(
            name="Агент английского языка",
            instructions="Ты должен отвечать на сообщения пользователя строго на английском языке",
            model="gpt-4.1-nano"
        )

        # Главный агент, который делает хенд-офф
        AIconsiltant = Agent[MemoryContext](
            name="AI-консультант",
            instructions= f"""
                Перед ответом на сообщение пользователя проанализируй историю диалога
                Избегай повторений
                Если диалог пуст, значит пока у вас диалога с пользователем не было
                {self.instructions}
                Если пользователь написал на казахском языке, то ты должен передать сообщение kz_agent и получить от него ответ.
                Если пользователь написал на английском языке, то ты должен передать сообщение en_agent и получить от него ответ.

            """,
            model="gpt-4o-mini",
            handoffs=[kz_agent, en_agent],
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

        with trace(workflow_name="Conversation", group_id=thread_id):
            # Запускаем агента с заданными входными данными
            result = await Runner.run(AIconsiltant, input=input_messages)

            # Сохраняем историю диалога
            await self.memory.save_memory(user_message, result.final_output)
            return result.final_output