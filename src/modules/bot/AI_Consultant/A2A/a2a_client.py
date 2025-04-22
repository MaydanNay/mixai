from src.a2a.client import A2AClient

# 1) Пример простого вызова агента без стриминга
async def call_agent_simple(agent_url: str, message: str) -> str:
    client = A2AClient(agent_url)
    result = await client({"text": message})
    return result.get("reply", "")