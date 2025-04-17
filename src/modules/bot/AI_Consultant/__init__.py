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
import sys
import io
import logging

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Получение API-ключа OpenAI из переменной окружения
openai_key = os.getenv('OPENAI_KEY')
client = AsyncOpenAI(api_key=openai_key)

# Конфигурация OpenAI SDK для Agents
set_default_openai_key(openai_key, True)
set_default_openai_client(client, True)
set_default_openai_api(responses)

# Настройка трассировки (tracing) для логирования и отладки
set_tracing_export_api_key(openai_key)
set_tracing_disabled(False)
set_trace_processors([])

# Обеспечиваем поддержку UTF-8 для stdout/stderr
# В Python 3.7+ метод reconfigure доступен у стандартных потоков
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Настройка логирования для openai.agents
logger = logging.getLogger("openai.agents")
logger.setLevel(logging.DEBUG)

# Попытка создать StreamHandler с поддержкой reconfigure
try:
    handler = logging.StreamHandler()
    if hasattr(handler.stream, 'reconfigure'):
        handler.stream.reconfigure(encoding='utf-8')
except Exception:
    # Фолбэк: оборачиваем stderr.buffer в текстовый поток
    utf8_err = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    handler = logging.StreamHandler(utf8_err)

# Опционально: форматирование сообщений логгера
formatter = logging.Formatter(
    '%(asctime)s %(name)s %(levelname)s: %(message)s'
)
handler.setFormatter(formatter)

# Добавляем обработчик к регистратору
logger.addHandler(handler)

# Дополнительно: при желании можно включить более подробный вывод stdout
# enable_verbose_stdout_logging()
