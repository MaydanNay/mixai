from agents import Agent
from src.modules.bot.server.mcp_pasiflora import ToolsMCPServer

# Создаём экземпляр MCP сервера
mcp_server = ToolsMCPServer(
    bot_id="your_bot_id",           # Укажи свой bot_id
    access_token="your_access_token", # Укажи свой access_token
    user_id="your_user_id"          # Укажи свой user_id
)