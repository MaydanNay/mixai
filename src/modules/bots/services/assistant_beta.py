import logging

from src.modules.bots.utils.retry import retry_async
from src.modules.bots.services.openai_synchronizer import OpenAIConnector

class CreateUpdate(OpenAIConnector):
    # Создает ассистента через OpenAI API и возвращает результат
    async def create_assistant(self, bot_name: str, instructions: str, model: str) -> dict:
        try:
            assistant = await retry_async(
                self.client.beta.assistants.create,
                name=bot_name,
                instructions=instructions,
                tools=[{"type": "file_search"}],
                tool_resources={"file_search": {"vector_store_ids": ["vs_123"]}},
                model=model
            )
            return assistant
        except Exception as e:
            logging.error(f"Ошибка при создании ассистента: {e}")
            raise

    # Обновляет ассистента через OpenAI API с новыми инструкциями
    async def update_assistant(self, assistant_id: str, new_instructions: str) -> dict:
        try:
            updated_assistant = await retry_async(
                self.client.beta.assistants.update,
                assistant_id=assistant_id,
                instructions=new_instructions
            )
            logging.info(f"Ассистент успешно обновлен: {updated_assistant}")
            return updated_assistant
        except Exception as e:
            logging.error(f"Ошибка при обновлении ассистента: {e}")
            raise