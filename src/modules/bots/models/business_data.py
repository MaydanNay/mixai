from typing import List
from pydantic import BaseModel
from pydantic import BaseModel, Field

# Основные данные о бизнесе
class BusinessData(BaseModel):
    # Основная информация о бизнесе
    business_name: str = Field(..., title="Название бизнеса", description="Например: 'MixAI'")
    business_niche: str = Field(..., title="Ниша и сфера бизнеса", description="Например: 'AI-технологии'")
    business_description: str = Field(..., title="Краткое описание бизнеса")

    # Дополнительная информация о бизнесе
    business_address: str = Field(..., title="Адрес бизнеса", description="Например: 'г.Уральск, ул.Курмангазы 100/1'")
    business_hours: str = Field(..., title="Время работы (со сколько до скольки)", description="Например: 'Круглосуточно' или 'с 9:00 до 18:00'")
    business_days: List[str] = Field(..., title="Работие дни недели", description="Например: ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']")
    business_delivery: List[str] = Field(..., title="Варианты доставки",description="Например: ['самовывоз', 'доставка']")
    business_payment: List[str] = Field(..., title="Варианты оплаты 2", description="Например: ['оплата сразу', 'оплата частями', 'оплата после доставки', 'не указывать']")
    business_payment_type: List[str] = Field(..., title="Варианты оплаты", description="Например: ['наличные', 'оплата картой', 'Q-код', 'не указывать']")

    # Контактная информация
    business_phone: str = None
    business_website: str = None
    business_instagram: str = None
    business_whatsapp: str = None
    business_telegram: str = None