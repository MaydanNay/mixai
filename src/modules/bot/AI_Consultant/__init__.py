import os, sys, io, logging
from dotenv import load_dotenv
from openai import AsyncOpenAI, responses
from agents import (
    enable_verbose_stdout_logging,
    set_default_openai_api,
    set_default_openai_client,
    set_default_openai_key,
    set_tracing_export_api_key,
    set_tracing_disabled,
    set_trace_processors
)

# Загрузка окружения
load_dotenv('src/config/.env', override=True)
openai_key = os.getenv('OPENAI_KEY')
client = AsyncOpenAI(api_key=openai_key)

# Конфиг OpenAI SDK
set_default_openai_key(openai_key, True)
set_default_openai_client(client, True)
set_default_openai_api(responses)
set_tracing_export_api_key(openai_key)
set_tracing_disabled(False)
set_trace_processors([])

# UTF-8 для stdout/stderr (Python 3.7+)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Настройка логирования
logger = logging.getLogger("openai.agents")
logger.setLevel(logging.DEBUG)

# Попытка использовать reconfigure потока
try:
    handler = logging.StreamHandler()
    if hasattr(handler.stream, 'reconfigure'):
        handler.stream.reconfigure(encoding='utf-8')
except Exception:
    utf8_err = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    handler = logging.StreamHandler(utf8_err)

# Файл-логгер с utf-8
file_handler = logging.FileHandler("debug.log", encoding="utf-8")
formatter = logging.Formatter('%(asctime)s %(name)s %(levelname)s: %(message)s')
handler.setFormatter(formatter)
file_handler.setFormatter(formatter)

logger.addHandler(handler)
logger.addHandler(file_handler)

# Если нужен более подробный stdout:
# enable_verbose_stdout_logging()
