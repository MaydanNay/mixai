import logging
import time
from typing import Dict
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException

registry: Dict[str, Dict] = {}
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AgentAuthenticator(BaseModel):
    id: str
    name: str
    url: str
    version: str
    capabilities: dict
    skills: list

def agent_auth(agents_router: APIRouter):
    """Добавляет обработчики маршрутов для регистрации, удаления, списка и heartbeat агентов.
    Аргументы:
        agents_router (APIRouter): объект FastAPI APIRouter, к которому будут привязаны маршруты.
    """
    @agents_router.post("/register")
    async def register(card: AgentAuthenticator):
        """Регистрирует нового агента.
        Args:
            card (AgentAuthenticator): данные агента, переданные в теле запроса.
        Returns:
            dict: статус регистрации: {'status': 'registered'}.
        """
        registry[card.id] = {
            "card": card,
            "last_heartbeat": time.time()
        }
        return {"status": "registered"}


    @agents_router.post("/deregister/{agent_id}")
    async def deregister(agent_id: str):
        """Удаляет агента из реестра по его ID.
        Args:
            agent_id (str): идентификатор агента, переданный как путь запроса.
        Returns:
            dict: статус удаления: {'status': 'deregistered'}.
        """
        if agent_id in registry:
            del registry[agent_id]
            return {"status": "deregistered"}
        raise HTTPException(status_code=404, detail="Агент не найден")


    @agents_router.get("/list")
    async def list_agents():
        """Возвращает список всех зарегистрированных агентов.
        Можно расширить фильтрацию по времени последнего heartbeat.
        Returns:
            list: список моделей AgentAuthenticator для всех агентов.
        """
        return [item["card"] for item in registry.values()]


    @agents_router.post("/heartbeat/{agent_id}")
    async def heartbeat(agent_id: str):
        """Обновляет отметку о времени жизни агента.
        Args:
            agent_id (str): идентификатор агента, переданный как путь запроса.
        Returns:
            dict: статус: {'status': 'alive'}.
        """
        if agent_id in registry:
            # обновляем время последнего heartbeat
            registry[agent_id]["last_heartbeat"] = time.time()
            return {"status": "alive"}
        raise HTTPException(status_code=404, detail="Агент не найден")