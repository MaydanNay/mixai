import os
import logging
from fastapi import FastAPI, APIRouter, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from openai import AsyncOpenAI
from dotenv import load_dotenv

# Настройка логирования
def setup_logging():
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # Файловый обработчик
    file_handler = logging.FileHandler('app.log', encoding='utf-8')
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(pathname)s - %(message)s')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Консольный обработчик
    console_handler = logging.StreamHandler()
    console_formatter = logging.Formatter('%(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

setup_logging()

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Константы
AI_RU = "AI‑консультант"
AI_EN = "AI‑consultant"

# Модель для валидации данных бизнеса, передаваемых из формы
class Business(BaseModel):
    name: str
    niche: str
    description: str
    product: str
    payment: str
    working_time: str
    phone: str
    whatsapp: str
    website: str
    instagram: str

# Функция обновления ассистента через OpenAI API
async def update_openai_assistant(new_instructions: str):
    openai_key = os.getenv('OPENAI_KEY')
    assistant_id = os.getenv('AI_Consultant')
    client = AsyncOpenAI(api_key=openai_key)
    try:
        updated_assistant = await client.beta.assistants.update(
            assistant_id=assistant_id,
            instructions=new_instructions
        )
        logging.info("Ассистент успешно обновлен:")
        logging.info(updated_assistant)
        return updated_assistant
    except Exception as e:
        logging.error(f"Ошибка при обновлении ассистента: {e}")
        raise e

def update_assistant(bot_routes: APIRouter, templates: Jinja2Templates):
    # GET-эндпоинт для отображения формы
    @bot_routes.get("/", response_class=HTMLResponse)
    async def get_form(request: Request):
        return templates.TemplateResponse("form.html", {"request": request})

    # POST-эндпоинт для обработки данных формы, формирования инструкции и обновления ассистента
    @bot_routes.post("/submit")
    async def submit_form(
        name: str = Form(...),
        niche: str = Form(...),
        description: str = Form(...),
        product: str = Form(...),
        payment: str = Form(...),
        working_time: str = Form(...),
        phone: str = Form(...),
        whatsapp: str = Form(...),
        website: str = Form(None),
        instagram: str = Form(...)
    ):
        # Если сайт не указан, подставляем значение по умолчанию
        website = website or "Не указан"

        # Собираем данные бизнеса в виде словаря
        business = {
            "name": name,
            "niche": niche,
            "description": description,
            "product": product,
            "payment": payment,
            "working_time": working_time,
            "contacts": {
                "phone": phone,
                "whatsapp": whatsapp,
                "website": website,
                "instagram": instagram
            }
        }
        business_info = f"""
    1. О компании:
    • Название: {business['name']}
    • Описание: {business['description']}

    2. Продукты и услуги:
    • {business['product']}
    • Дополнительно: {business['niche']}
    • Способы оплаты: {business['payment']}
    • Время работы: {business['working_time']}
    • Контакты: Телефон {business['contacts']['phone']}, WhatsApp {business['contacts']['whatsapp']},
        Сайт: {business['contacts']['website']}, Instagram: {business['contacts']['instagram']}
    """

        role_instructions = f"""
    Роль:
    Ты – {AI_RU} компании {business['name']}.
    Твоя задача – помогать пользователям с вопросами о компании, оформлять заказы и предоставлять корректную информацию.
    Цель – создать персонализированный, дружелюбный диалог, выявить предпочтения клиента и повысить конверсию.
    """

        rules = f"""
    Правила:
    1. Отвечай кратко, чётко и по теме, сохраняя дружелюбный тон.
    2. Форматируй ответы короткими абзацами с разделением важной информации пустыми строками.
    3. При вопросах, не относящихся напрямую к {business['name']}, интегрируй упоминание о наших продуктах.
    4. Не изменяй предоставленные ссылки – передавай их в исходном виде.
    5. При запросе связаться с менеджером предоставляй контакты:
    - Телефон: {business['contacts']['phone']}
    - WhatsApp: {business['contacts']['whatsapp']}
    6. Если речь идёт об оформлении заказа, запрашивай ключевые данные: имя, номер телефона, дату и время.
    """

        functions_instructions = f"""
    Основные функции:
    • Определять язык пользователя (русский, казахский, английский) и вести диалог на нем.
    • Приветствовать пользователя согласно языковой локали:
    - Русский: "Здравствуйте, я {AI_RU} компании {business['name']}. Чем могу помочь? 😊"
    - Казахский: "Сәлеметсіз бе, мен {business['name']} компаниясының {AI_RU}. Мен сізге қалай көмектесе аламын? 😊"
    - Английский: "Hello, I am the {AI_EN} of {business['name']}. How can I assist you? 😊"
    • При запросах на помощь в оформлении заказа собирать данные (имя, телефон, дата, время).
    • При запросе связи с менеджером направлять к контактам компании.
    """

        sales_funnel = f"""
    Воронка продаж:
    1. Приветствие и установление контакта.
    2. Уточнение цели покупки: спроси, для кого предназначен продукт.
    3. Персонализация предложения:
    - Для разных целевых групп сформулируй индивидуальное предложение.
    4. Рекомендация конкретного предложения с кратким описанием.
    5. Выбор упаковки или варианта услуги – уточни предпочтения клиента.
    6. Завершение: сбор данных для оформления заказа и предложение подтвердить заказ.
    """

        # Объединяем все части инструкции в один итоговый текст
        data_instructions = "\n".join([
            business_info,
            role_instructions,
            rules,
            functions_instructions,
            sales_funnel
        ])

        # Обновляем ассистента с полученными инструкциями
        updated_assistant = await update_openai_assistant(data_instructions)

        return {
            "status": "success",
            "data": business,
            "assistant_update": updated_assistant
        }