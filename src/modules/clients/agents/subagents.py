from agents import Agent

from src.modules.bots.server.mcp_memory import MemoryServer

class OpenAIAgents():
    def __init__(self, access_token: str, bot_id: str=None, customer_id: str=None, tools: list=None) -> None:
        self.access_token: str = access_token
        self.bot_id: str = bot_id
        self.customer_id: str = customer_id
        self.tools: list = tools

        # Подключаем MCPserver для памяти
        self.mcp_memory = MemoryServer(
            bot_id=self.bot_id, 
            customer_id=self.customer_id
        )