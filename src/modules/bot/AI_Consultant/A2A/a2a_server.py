# from fastapi import FastAPI
# from src.a2a.types import A2AServer, A2ARequest, A2AResponse

# server = A2AServer()

# def a2a(a2a_router: FastAPI):
#     @a2a_router.post("/a2a/tasks/send")
#     async def tasks_send(a2a_req: A2ARequest):
#         # Обрабатываем payload из другого агента
#         result = await process_request(a2a_req.payload)
#         return A2AResponse(success=True, data={"reply": result})

#     @a2a_router.get("/.well-known/agent.json")
#     async def agent_card():
#         return load_agent_card()
