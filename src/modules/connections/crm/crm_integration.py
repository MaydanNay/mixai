from abc import ABC, abstractmethod

# Базовый класс интеграции CRM-систем
class CRMIntegration(ABC):
    @abstractmethod
    async def fetch(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        """
        Запускает процесс работы с CRM для конкретного AI-бота.
        """
        pass

    @abstractmethod
    async def update(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        """
        Запускает процесс работы с CRM для конкретного AI-бота.
        """
        pass

    @abstractmethod
    async def create(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        """
        Запускает процесс работы с CRM для конкретного AI-бота.
        """
        pass

