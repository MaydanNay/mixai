import json
import logging
import asyncio

from src.modules.clients.agents.agent import AI_assistant
from src.modules.bots.foryouflowers.agent import AI_consultant
from src.modules.bots.utils.image_processing import process_user_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.whatsapp.send_message_whatsapp import send_whatsapp_message
from src.modules.bots.handler.handler_agent_response import assistant_response_handler

class Dispatch():
    def __init__(self, 
            bot_id: str, 
            access_token: str, 
            customer_id: str, 
            crm: str = None, 
            channel: str = None, 
            manager: str = None, 
            customer_name: str = None, 
            assistant_name: str = None,
            display_phone_number: str = None
        ) -> None:

        self.bot_id = bot_id
        self.access_token = access_token
        self.customer_id = customer_id
        self.crm = crm

        self.channel = channel
        self.manager = manager
        self.customer_name = customer_name
        self.assistant_name = assistant_name
        self.display_phone_number = display_phone_number

    async def dispatch_user_message(self, content: str ) -> str:
        """Отправляет ответ агента пользователю
        """
        if self.assistant_name == "AI_assistant":
            ai = AI_assistant(self.bot_id, self.access_token, self.customer_id, self.channel, self.customer_name, self.assistant_name)
            assistant_response: str = await asyncio.wait_for(ai.invoke(user_message=content, session_id=self.bot_id), timeout=60)
        else:
            ai = AI_consultant(self.bot_id, self.access_token, self.customer_id, self.crm, self.channel, self.customer_name, self.assistant_name)
            assistant_response: str = await asyncio.wait_for(ai.invoke_for_user(user_message=content, session_id=self.bot_id), timeout=60)
        
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        assistant_messages = await assistant_response_handler.process_and_split_block_response(
            assistant_response, max_length=999
        )
        logging.info(f"assistant_messages перед отправкой пользователю: {json.dumps(assistant_messages, indent=4, ensure_ascii=False)}")

        MAX_RETRIES = 3
        for assistant_message in assistant_messages:
            retries = 0
            while retries < MAX_RETRIES:
                try:
                    image_request = process_user_message(assistant_message["text_response"])
                    if not isinstance(assistant_message["text_response"], str):
                        logging.error(f"Некорректный формат ответа: {assistant_message}")
                        raise ValueError("Ответ ассистента должен быть строкой")

                    if self.channel == "instagram":
                        await send_message_user(
                            self.access_token, self.customer_id, 
                            assistant_message["text_response"], 
                            assistant_message.get("image_response") or image_request
                        )
                    
                    if self.channel == "whatsapp_business_account":
                        await send_whatsapp_message(
                            self.access_token,
                            self.display_phone_number,
                            self.customer_id,
                            assistant_message["text_response"],
                            assistant_message.get("image_response") or image_request,
                        )
                    
                    if self.channel == "ws":
                        await self.manager.send_personal_message(
                            access_token=self.access_token, 
                            customer_id=self.customer_id, 
                            assistant_text=assistant_message["text_response"], 
                            assistant_image=assistant_message.get("image_response") or image_request
                        )
                    
                    logging.info(f"Отправка сообщения пользователю {self.customer_id}: {assistant_message}\n")
                    break
                except Exception as e:
                    retries += 1
                    logging.warning(f"Попытка {retries} для {self.customer_id}: {e}")
                    if retries == MAX_RETRIES:
                        logging.error(f"Не удалось отправить сообщение после {MAX_RETRIES} попыток: {e}")
                        raise
                    await asyncio.sleep(1)

        return assistant_response