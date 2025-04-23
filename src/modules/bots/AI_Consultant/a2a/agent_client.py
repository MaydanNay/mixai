from src.a2a.client import A2AClient, A2ACardResolver

resolver = A2ACardResolver("https://mxr.kz/a2a/foryouflowers")
agent_b_card = resolver.get_agent_card()

async def call_agent_simple(agent_url: str, message: str) -> str:
    client = A2AClient(agent_b_card)
    result = await client.send_task_streaming(
        {
            "parts": [
                {"type": "TextPart", "text": message}
            ]
        }
    )
    return result.get("reply", "")