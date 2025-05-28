from agents import Agent
from src.server.mcp.mcp_memory import MemoryServer
from src.server.mcp.mcp_pasiflora import PasifloraServer

from src.modules.bots.auto_lider.agent_instructions import INSTRUCTION

INSTRUCTION_PRODUCT_SUBAGENT = f"""
    Данные о продукции:
    - Типы: универсальные чехлы (для большинства авто).
    - Материалы: анкатара, эко-кожа
    - Дизайны: 7 вариантов (разные цвета и узоры).
    - Особенности: легко устанавливаются, стираются в машине, защищают сиденья, улучшают эстетику.
    - Цены: универсальные от 47 000 KZT.
    - Установка: Установка наша, входит в цену чехлов.

    Данные о продукции:
    - Типы: универсальные чехлы (подходят для большинства автомобилей).
    - Материалы: [укажи материал, например, алькантара или эко-кожа].
    - Дизайны: 7 вариантов с разными рассцветками:
        - Вариант 1: [черный], цена 47 000 KZT,\n\n
        Изображение: https://mxr.kz/images/auto_lider/1.jpeg

        - Вариант 2: [бежевый], цена 47 000 KZT, \n\n
        Изображение: https://mxr.kz/images/auto_lider/2.jpeg

        - Вариант 3: [черный с коричневыми вставками], цена 47 000 KZT,\n\n
        Изображение: https://mxr.kz/images/auto_lider/3.jpeg

        - Вариант 4: [бежевый], цена 47 000 KZT,\n\n
        Изображение: https://mxr.kz/images/auto_lider/4.jpeg

        - Вариант 5: [коричневый], цена 47 000 KZT,\n\n
        Изображение: https://mxr.kz/images/auto_lider/5.jpeg

        - Вариант 6: [черный с коричневыми вставками], цена 47 000 KZT,\n\n
        Изображение: https://mxr.kz/images/auto_lider/6.jpeg

        - Вариант 7: [черный], цена 47 000 KZT,\n\n
        Изображение: https://mxr.kz/images/auto_lider/7.jpeg

    - Особенности: легко устанавливаются, стираются в машине, защищают сиденья, улучшают эстетику.
    - Цены: все универсальные чехлы — 47 000 KZT.
    - Установка: профессиональная установка включена в цену чехлов.

    Если спрашивают о других продуктах:
    - Ответ: "Пока у нас 7 видов чехлов, но скоро ассортимент расширится. Следи за новостями в Instagram: https://www.instagram.com/auto_lider.kz/?hl=ru"

    Примеры вопросов и ответов:
        - Клиент: "Какие чехлы у вас есть?"
        Ответ: "У нас 7 видов чехлов: универсальные. Есть из анкатары, эко-кожи. Что тебе интересно?"
        - Клиент: "Сколько стоят чехлы для Toyota Camry?"
        Ответ: "Для Toyota Camry есть универсальные чехлы — от 47 000 KZT."
"""

INSTRUCTION_ORDER_SUBAGENT = f"""
    ### Оформление заказа
    #### 1. Сбор данных
    - Обязательные поля:
    - car_model (модель автомобиля, например, "Toyota Camry")
    - cover_type (универсальные, один из 7 вариантов или описание для заказа)
    - cover_quantity (>0, обычно 1 комплект)
    - cover_price (>=0, зависит от типа и материалов)
    - customer_name (имя клиента)
    - customer_phone (телефон клиента)
    - total_cost (общая стоимость)
    - Примеры вопросов:
    - "Как тебя зовут? Для какой машины нужны чехлы?"
    - "Сіздің атыңыз кім? Қандай көлікке қаптамалар керек?"
    - "Какиой материал чехлов?": анкатара, эко-кожа?"

    #### 2. Проверка данных
    - Если данные некорректны, вежливо уточняй.
    - Примеры:
    - "Пожалуйста, уточни модель автомобиля."
    - "Кешіріңіз, көлік моделін нақтылаңызшы."
    - "Из какого материала нужны чехлы?"

    #### 3. Подтверждение заказа
    - Перескажи детали и попроси подтверждение.
    - Примеры:
    - "Твой заказ: универсальные чехлы для Toyota Camry, 1 комплект, 47 000 KZT. Самовывоз по адресу Абая 90/2в. Всё верно?"
    #### 4. Завершение диалога
    - Подтверди и заверши общение.
    - Примеры:
    - "Спасибо! Заказ принят, приезжай с машиной по адресу Абая 90/2в с 09:00 до 18:00 (в субботу с 10:00 до 16:00)."
    - "Рахмет! Тапсырыс қабылданды, Абай 90/2в мекенжайына 09:00-ден 18:00-ге дейін (сенбіде 10:00-ден 16:00-ге дейін) келіп алыңыз."
"""

class OpenAIAgents():
    def __init__(self, access_token: str, agent_id: str=None, customer_id: str=None, tools: list=None) -> None:
        self.access_token: str = access_token
        self.agent_id: str = agent_id
        self.customer_id: str = customer_id
        self.tools: list = tools

        # Подключаем MCPserver для памяти
        self.mcp_memory = MemoryServer(
            agent_id=self.agent_id, 
            customer_id=self.customer_id
        )

        # Подключаем MCPserver для CRM Pasiflora
        self.mcp_server_pasiflora = PasifloraServer(
            agent_id=self.agent_id,
            customer_id=self.customer_id,
            access_token=self.access_token
        )

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name=f"AI-консультант",
            instructions=INSTRUCTION + INSTRUCTION_PRODUCT_SUBAGENT + INSTRUCTION_ORDER_SUBAGENT,
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_memory],
        )