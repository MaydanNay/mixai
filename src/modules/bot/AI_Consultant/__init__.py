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
import logging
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

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8",
)

# Включение подробного логирования в stdout
enable_verbose_stdout_logging()