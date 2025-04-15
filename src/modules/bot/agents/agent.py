from dataclasses import dataclass
from agents import Agent, ModelSettings, RunContextWrapper, Runner, function_tool

@dataclass
class UserContext:
    user_message: str

    async def fetch_user_message(self) -> str:
        return self.user_message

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
        )

        kz_agent = Agent(
            name="Агент казахского языка",
            instructions="Ты должен отвечать на сообщения пользователя строго на казахском языке",
        )

        en_agent = Agent(
            name="Агент английского языка",
            instructions="Ты должен отвечать на сообщения пользователя строго на английском языке",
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

        # Передаём сообщение пользователя агенту через Runner.run().
        result = await Runner.run(AIconsiltant, self.user_message)
        return result.final_output