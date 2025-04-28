import asyncio
import json
import logging
from fastapi import APIRouter, Request, WebSocket

from src.modules.clients.agents.agent import AI_assistant
from src.modules.bots.utils.image_processing import process_user_message
from src.modules.bots.handler.handler_agent_response import assistant_response_handler

def chat(mixs_router: APIRouter, templates):
    bot_id = "1"
    access_token = "1"
    customer_id = "111"
    ai = AI_assistant(bot_id=bot_id, access_token=access_token, customer_id=customer_id)

    @mixs_router.get("/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("chat.html", {"request": request})

    @mixs_router.websocket("/ws/chat")
    async def websocket_chat(websocket: WebSocket):
        await websocket.accept()
        try:
            while True:
                data = await websocket.receive_json()
                user_msg = data.get("message", "")
                logging.info(user_msg)

                # Запрос к агенту
                try:
                    assistant_raw = await asyncio.wait_for(ai.invoke(user_msg, bot_id), timeout=60)
                    logging.info(f"[websocket_chat] assistant_raw:{json.dumps(assistant_raw, indent=2, ensure_ascii=False, default=str)}")

                    if not assistant_raw:
                        await websocket.send_json({"error": "Ответ ассистента не получен"})
                        return
                except asyncio.TimeoutError:
                    await websocket.send_json({"error": "Превышено время ожидания ответа"})
                    return
                
                # Разбиваем и чистим ответ на блоки
                assistant_blocks = assistant_response_handler.process_and_split_block_response(
                    assistant_raw, max_length=999
                )
                for block in assistant_blocks:
                    # await websocket.send_json({
                    #     "text_response": block["text_response"], 
                    #     "image_response": block["image_response"] or "",
                    #     "image_request": process_user_message(block["text_response"])})
                    
                    await websocket.send_json({
                        "text_response": block.get("text_response", "") or "" ,
                        "image_response": block.get("image_response", "") or process_user_message(block.get("text_response"))
                    })

                # # Для каждого блока шлём отдельно
                # for block in assistant_blocks:
                #     text = block.get("text_response", "") or ""
                #     img_url = block.get("image_response") or ""
                #     image_request = process_user_message(text)

                    # payload = {
                    #     "text_response": text,
                    #     "image_response": img_url or image_request
                    # }
                    # await websocket.send_json(payload)
        except Exception as e:
            logging.error(f"WebSocket closed with error: {e}")
            await websocket.close()
