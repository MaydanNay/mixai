import asyncio
import logging 
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, status, Body
from fastapi.encoders import jsonable_encoder

from src.modules.connections.crm.poster.poster_integration import PosterIntegration
from src.modules.connections.crm.crm_integration import AuthenticationError, CRMIntegration
from src.modules.connections.crm.pasiflora.pasiflora_integration import PasifloraIntegration

class CrmRequest(BaseModel):
    bot_id: str
    crm: str
    crm_username: str
    crm_password: str

# Фабрика интеграций
def get_crm_integration(crm: str) -> CRMIntegration:
    logging.debug(f"Получение интеграции для CRM: {crm}")
    crm_lower = crm.lower()
    if crm_lower == 'pasiflora':
        return PasifloraIntegration()
    elif crm_lower == 'poster':
        return PosterIntegration()
    else:
        raise ValueError(f"Неизвестная CRM-система: {crm}")

# Основная функция запуска интеграции
async def run_bot_crm_process(bot_id: str, crm: str, crm_username: str, crm_password: str):
    logging.debug(f"Запуск процесса интеграции для bot_id: {bot_id}, CRM: {crm}")
    crm_integration = get_crm_integration(crm)
    logging.debug(f"Выбрана интеграция: {crm_integration.__class__.__name__} для CRM: {crm}")

    # Выполняем аутентификацию и возвращаем результат auth
    auth_result = await crm_integration.auth(bot_id, crm_username, crm_password)
    logging.debug(f"Результат аутентификации для bot_id {bot_id}: {auth_result}")

    # Если аутентификация успешна, запускаем процесс извлечения данных в фоновом режиме
    if auth_result.get("status") == "success":
        asyncio.create_task(crm_integration.fetch(bot_id, crm_username, crm_password))
    
    return {"bot_id": bot_id, "crm": crm, "auth": auth_result}

def crm(crm_router: APIRouter):
    @crm_router.post("/run")
    async def run_crm(data: CrmRequest = Body(...)):
        logging.debug(f"Получен запрос на интеграцию с данными: {data.model_dump()()}")
        try:
            result = await run_bot_crm_process(
                data.bot_id, data.crm, data.crm_username, data.crm_password
            )
            logging.debug(f"Интеграция выполнена успешно для bot_id {data.bot_id}")
            return {"status": "success", "result": jsonable_encoder(result)}
        
        except ValueError as e:
            logging.error(f"[{data.bot_id}] Ошибка ValueError: {e}")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        
        except AuthenticationError as e:
            logging.error(f"[{data.bot_id}] Ошибка AuthenticationError: {e}")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

        except Exception as e:
            logging.error(f"[{data.bot_id}] Ошибка интеграции: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Внутренняя ошибка сервера"
            )
