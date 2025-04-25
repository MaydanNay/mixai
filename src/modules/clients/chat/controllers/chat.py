import asyncio
import logging
from fastapi import APIRouter, Request, WebSocket

from src.modules.clients.agents.agent import AI_assistant
from src.modules.bots.utils.image_processing import process_user_message
from src.modules.bots.services.assistant_response_handler import assistant_response_handler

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
                # Для каждого блока шлём отдельно
                for block in assistant_blocks:
                    text = block.get("text_response", "") or ""
                    img_url = block.get("image_response") or ""
                    image_request = process_user_message(text)

                    payload = {
                        "text_response": text,
                        "image_response": img_url or image_request
                    }
                    await websocket.send_json(payload)

                    # Пытаться отправить с retry
                    # retries = 0
                    # while True:
                    #     try:
                    #         if img_url:
                    #             await websocket.send_json({"image_response": img_url})
                    #         else:
                    #             await websocket.send_text(text)
                    #     except Exception as e:
                    #         logging.error(f"Ошибка отправки: {e}")
                    #         await websocket.close()
                    #         return
                        # try:
                        #     if img_url:
                        #         await websocket.send_json({"image_response": img_url})
                        #     else:
                        #         await websocket.send_text(text)
                        #     break
                        # except Exception as e:
                        #     retries += 1
                        #     logging.warning(f"Retry {retries} for {customer_id}: {e}")
                        #     if retries >= MAX_RETRIES:
                        #         logging.error(f"Failed after {MAX_RETRIES} attempts: {e}")
                        #         raise
                        #     await asyncio.sleep(1)
        except Exception as e:
            logging.error(f"WebSocket closed with error: {e}")
            await websocket.close()
