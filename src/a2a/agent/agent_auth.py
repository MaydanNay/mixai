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




# Создаем словарь с данными об агентах
agent_business_dict = {
    "Агент консультант цветочного магазина foryouflowers": {
        "business_name": "For You Flowers",
        "business_niche": "Цветочный магазин",
        "agent_card": "https://mxr.kz/a2a/foryouflowers"
    },
    "Агент консультант кофейни Chernika": {
        "business_name": "Chernika",
        "business_niche": "Кафе и ресторан",
        "agent_card": "https://mxr.kz/a2a/chernika"
    },
    "Агент консультант кофейни Burbon": {
        "business_name": "Burbon",
        "business_niche": "Кафе и ресторан",
        "agent_card": "https://mxr.kz/a2a/burbon"
    }
}

def determine_agent(request: str) -> str | None:
    """Определяет имя агента из agent_business_dict на основе названия заведения или ниши.
    """
    request_lower = request.lower()

    # Если пользователь явно указал название заведения
    for agent_key, details in agent_business_dict.items():
        name_lower = details.get("business_name", "").lower()
        if name_lower in request_lower:
            return agent_key
        
    # Поддерживаемые ниши и ключевые слова
    if "цветы" in request_lower or "flower" in request_lower:
        target_niche = "Цветочный магазин"
    elif "кофе и еда" in request_lower or "cafe" in request_lower or "кофейня" in request_lower:
        target_niche = "Кафе и ресторан"
    else:
        return None

    # Ищем первого подходящего агента по нише
    for agent_key, details in agent_business_dict.items():
        if details.get("business_niche") == target_niche:
            return agent_key

    return None


def get_agent_url(agent_name: str) -> str | None:
    """Возвращает URL карточки агента по его имени.
    """
    details = agent_business_dict.get(agent_name)
    logger.info(f"Выбран {details.get('agent_card')} для {details.get('business_name')}")
    if details:
        return details.get("agent_card")
    return None