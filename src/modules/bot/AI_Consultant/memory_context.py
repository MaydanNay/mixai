import os
import json
import time
import uuid
import random
import asyncio
import logging
from dataclasses import dataclass, field
from collections import deque

# Реализация MemoryContext для хранения истории сообщений
@dataclass
class MemoryContext:
    bot_id: str
    customer_id: str
    messages: deque = field(default_factory=lambda: deque(maxlen=100))

    def add_message(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})

    def get_memory(self) -> list:
        return list(self.messages)