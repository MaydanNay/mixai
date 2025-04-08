import logging

from src.modules.connections.crm.crm_integration import CRMIntegration
from src.modules.connections.crm.poster.poster_integration import PosterIntegration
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

# Запуск процесса интеграции с CRM
async def run_bot_crm_process(bot_id: str, crm: str, crm_username: str, crm_password: str):
    try:
        crm_integration = get_crm_integration(crm)
        await crm_integration.fetch(bot_id, crm_username, crm_password)
    except Exception as e:
        logging.error(f"[{bot_id}] Ошибка запуска процесса интеграции: {e}")