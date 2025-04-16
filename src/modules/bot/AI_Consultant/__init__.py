from agents import (
    enable_verbose_stdout_logging, 
    set_default_openai_api, 
    set_default_openai_client, 
    set_default_openai_key,
    set_tracing_export_api_key,
    set_tracing_disabled,
    set_trace_processors
)

import os
from dotenv import load_dotenv
from openai import AsyncOpenAI, responses

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Получаем API-ключ OpenAI из переменной окружения
openai_key = os.getenv('OPENAI_KEY')
client = AsyncOpenAI(api_key=openai_key)

# Конфигурация OpenAI SDK для Agents
set_default_openai_key(openai_key, True)

# Устанавливаем класс клиента OpenAI, который будет использоваться.
set_default_openai_client(client, True)

# Устанавливаем модуль API, который будет использоваться.
set_default_openai_api(responses)

# Настройка трассировки (tracing) для логирования и отладки
set_tracing_export_api_key(openai_key)

# Указываем, что не нужно отключать механизм трассировки
set_tracing_disabled(False)

# Функция set_trace_processors задаёт список процессоров трассировки.
set_trace_processors([])

# Включение подробного логирования в stdout
# enable_verbose_stdout_logging()

import logging

import logging

# Получение регистратора
logger = logging.getLogger("openai.agents")

# Установка уровня DEBUG
logger.setLevel(logging.DEBUG)

# Создание обработчика для вывода в stderr
handler = logging.StreamHandler()

# Указание кодировки UTF-8
handler.stream.reconfigure(encoding='utf-8')

# Добавление обработчика к регистратору
logger.addHandler(handler)