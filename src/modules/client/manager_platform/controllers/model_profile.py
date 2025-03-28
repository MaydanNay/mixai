from datetime import date
from pydantic import BaseModel, EmailStr, field_validator

class ManagerProfileForm(BaseModel):
    nickname: str
    full_name: str
    phone_number: str
    email: EmailStr
    city: str
    birthdate: date

    @field_validator("phone_number")
    def validate_phone(cls, v):
        v = v.strip()
        # Если номер уже начинается с '+', оставляем как есть
        if not v.startswith("+"):
            # Если номер начинается с '8', заменяем первую цифру на '+7'
            if v.startswith("8"):
                v = "+7" + v[1:]
            elif v.startswith("7"):
                v = "+7" + v
            else:
                # Если не начинается с '8', просто добавляем '+'
                v = "+7" + v
        # Пример простой проверки на длину, можно добавить дополнительные условия
        if len(v) < 10:
            raise ValueError("Некорректный номер телефона")
        return v