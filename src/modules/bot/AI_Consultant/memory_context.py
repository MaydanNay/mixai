import os
import json
import time
import uuid
import random
import asyncio
import logging
from dataclasses import dataclass, field
from collections import deque

from src.database.db_queries_bot import bot_db

# Реализация MemoryContext для хранения истории сообщений
@dataclass
class MemoryContext:
    bot_id: str
    customer_id: str
    messages: deque = field(default_factory=lambda: deque(maxlen=100))

    async def get_memory(self) -> list[dict]:
        """Получает историю диалога с пользователем"""
        memory = await bot_db.get_bot_customer_messages(self.customer_id)

        logging.info(f"История диалога {self.customer_id}: {memory}")
        return memory or []
    
    async def save_memory(self, user_message, assistant_messages) -> None:
        """Сохраняет сообщение пользователя и ответ ассистента в базу данных"""
        user_record = {"role": "user", "content": user_message}
        assistant_records = {"role": "assistant", "content": assistant_messages}

        # Сохраняем в кэш
        self.messages.append(user_record)
        self.messages.append(assistant_records)

        # Отправляем запрос на сохранение данных в базу данных
        await bot_db.insert_bot_customer_messages(
            customer_id=self.customer_id, 
            customer_message=user_record, 
            assistant_response=assistant_records
        )