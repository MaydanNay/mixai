from enum import Enum
from pydantic import BaseModel, Field

# Новый Enum для выбора стиля общения ассистента
class AssistantStyle(str, Enum):
    friendly = "дружелюбный (на ты)"
    professional = "профессиональный (на вы)"
    addaptive = "адаптивный (на ты и на вы)"
    
# Модель для настроек AI-сотрудника
class AssistantSettings(BaseModel):
    name: str = Field(..., title="Имя AI-сотрудника")
    style: AssistantStyle = Field(..., title="Стиль общения")