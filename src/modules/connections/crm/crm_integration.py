from abc import ABC, abstractmethod

class AuthenticationError(Exception):
    """
    Ошибка аутентификации: неверный логин или пароль.
    """
    pass

# Базовый класс интеграции CRM-систем
class CRMIntegration(ABC):
    @abstractmethod
    async def fetch(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        """
        Запускает процесс извлечения данных из CRM для конкретного AI-сотрудника.
        """
        pass

    @abstractmethod
    async def update(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        """
        Запускает процесс обновления данных в CRM для конкретного AI-сотрудника.
        """
        pass

    @abstractmethod
    async def create(self, bot_id: str, bot_name: str, crm_username: str, crm_password: str):
        """
        Запускает процесс создания данных в CRM для конкретного AI-сотрудника.
        """
        pass

