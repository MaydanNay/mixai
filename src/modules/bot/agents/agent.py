import logging
import asyncio
from dataclasses import dataclass
from agents import Agent, ModelSettings, RunContextWrapper, Runner, function_tool, trace

class AIConsultant():
    def __init__(self, instructions: str = None, tools: list = None, user_message: str = None) -> None:
        self.instructions: str = instructions
        self.tools: list = tools
        self.user_message: str = user_message

    async def language_agent(self) -> str:
        """
        Создаём агентов для каждого языка
        """
        ru_agent = Agent(
            name="Агент русского языка",
            instructions="Ты должен отвечать на сообщения пользователя строго на русском языке",
            model="gpt-4.1-nano"
        )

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
        AIconsiltant = Agent(
            name="AI-консультант",
            instructions="""
                Ты должен определять язык пользователя и передавать его сообщение соответствующему агенту.
                Если пользователь написал на русском языке, то ты должен передать сообщение ru_agent и получить от него ответ.
                Если пользователь написал на казахском языке, то ты должен передать сообщение kz_agent и получить от него ответ.
                Если пользователь написал на английском языке, то ты должен передать сообщение en_agent и получить от него ответ.
            """,
            model="gpt-4o-mini",
            handoffs=[ru_agent, kz_agent, en_agent],
        )

    async def AI_consultant(self) -> str:
        AIconsiltant = Agent(
            name="AI-консультант",
            instructions=self.instructions,
            model="gpt-4.1-nano"
        )

        logging.info(f"Инструкция: {self.instructions}")

        group_id = "your_unique_conversation_id"  # или генерируйте динамически

        # Запускаем агента
        with trace(workflow_name="Conversation", group_id=group_id):
            
            result = await Runner.run(AIconsiltant, self.user_message)
            return result.final_output