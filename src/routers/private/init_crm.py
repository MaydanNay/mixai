import logging
from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.modules.connections.crm.poster.poster_integration import PosterIntegration
from src.modules.connections.crm.crm_integration import AuthenticationError, CRMIntegration
from src.modules.connections.crm.pasiflora.pasiflora_integration import PasifloraIntegration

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
    async def run_crm(bot_id: str, crm: str, crm_username: str, crm_password: str):
        try:
            result = await run_bot_crm_process(bot_id, crm, crm_username, crm_password)
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"status": "success", "result": result}
            )
        
        except ValueError as e:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"status": "error", "detail": str(e)}
            )
        
        except AuthenticationError as e:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"status": "error", "detail": str(e)}
            )

        except Exception as e:
            logging.error(f"[{bot_id}] Ошибка интеграции: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"status": "error", "detail": "Внутренняя ошибка сервера"}
            )
