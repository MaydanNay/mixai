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
    crm_lower = crm.lower()
    if crm_lower == 'pasiflora':
        return PasifloraIntegration()
    elif crm_lower == 'poster':
        return PosterIntegration()
    else:
        raise ValueError(f"Неизвестная CRM-система: {crm}")

# Основная функция запуска интеграции
async def run_bot_crm_process(bot_id: str, crm: str, crm_username: str, crm_password: str):
    crm_integration = get_crm_integration(crm)
    result = await crm_integration.fetch(bot_id, crm_username, crm_password)
    return {"bot_id": bot_id, "crm": crm, "data": result}

def crm(crm_router: APIRouter):
    @crm_router.post("/run")
    async def run_crm(data: CrmRequest = Body(...)):
        try:
            result = await run_bot_crm_process(
                data.bot_id, data.crm, data.crm_username, data.crm_password
            )
            return {"status": "success", "result": jsonable_encoder(result)}
        
        # try:
        #     result = await run_bot_crm_process(bot_id, crm, crm_username, crm_password)
        #     return {"status": "success", "result": jsonable_encoder(result)}
        
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        
        except AuthenticationError as e:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

        except Exception as e:
            logging.error(f"[{data.bot_id}] Ошибка интеграции: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Внутренняя ошибка сервера"
            )
