from fastapi import APIRouter, Query, HTTPException

from src.database.db_queries_bot import bot_db

def chats_waba(private_router: APIRouter):
    @private_router.get("/chatss", summary="Список всех чатов (контактов)")
    async def list_chats(agent_id: str = Query(..., description="ID вашего бота/агента")):
        customers = await bot_db.get_bot_customers(agent_id)
        return {"chats": customers}

    # @private_router.get("/{customer_id}/messages", summary="История диалога с конкретным контактом")
    # async def get_history(
    #     customer_id: str,
    #     agent_id: str = Query(..., description="ID вашего бота/агента")
    # ):
    #     # 1) проверим, есть ли такой контакт
    #     all_customers = await bot_db.get_bot_customers(agent_id)
    #     if not any(c["customer_id"] == customer_id for c in all_customers):
    #         raise HTTPException(status_code=404, detail="Контакт не найден")

    #     # 2) достаём историю
    #     rows = await bot_db.get_bot_customer_messages(agent_id, customer_id)
    #     # rows: list of dict с полями customer_message и assistant_response (JSON)
    #     # соберём единый массив сообщений в хронологии
    #     history: list[dict] = []
    #     for rec in rows:
    #         # rec["customer_message"] и rec["assistant_response"] — уже JSON-объекты вида
    #         # {"role": "user"/"assistant", "content": "..."}
    #         history.append(rec["customer_message"])
    #         history.append(rec["assistant_response"])
    #     return {"messages": history}
