FROM python:3.13-slim-bookworm

# Обновляем OS‑пакеты, ставим Chromium + chromium-driver + postgresql-client
RUN apt-get update \
    && apt-get install -y \
        chromium \
        chromium-driver \
        fonts-liberation \
        libnss3 \
        libxss1 \
        libatk-bridge2.0-0 \
        libgtk-3-0 \
        postgresql-client \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/bin/chromium /usr/bin/chromium-browser \
    && chmod +x /usr/lib/chromium/chromedriver \
    && ls -l /usr/lib/chromium/chromedriver \
    && ln -sf /usr/lib/chromium/chromedriver /usr/bin/chromedriver \
    && ls -l /usr/bin/chromedriver\
    && echo "Проверка установки ChromeDriver:" \
    && find / -name chromedriver 2>/dev/null || echo "ChromeDriver не найден"

RUN CHROMEDRIVER_PATH=$(find / -name chromedriver 2>/dev/null | head -n 1) \
    && if [ -z "$CHROMEDRIVER_PATH" ]; then echo "ChromeDriver не найден"; exit 1; fi \
    && ln -sf "$CHROMEDRIVER_PATH" /usr/bin/chromedriver \
    && chmod +x "$CHROMEDRIVER_PATH" \
    && ls -l /usr/bin/chromedriver

# Рабочая папка
WORKDIR /app

# Копируем зависимости и ставим их
COPY requirements.txt wait-for-pg.sh ./
RUN chmod +x wait-for-pg.sh \
    && pip install --no-cache-dir -r requirements.txt \
    && mkdir -p .uploads/business .uploads/manager .download

# Копируем исходники
COPY src/ src/

# Запуск приложения
CMD ["bash","-lc","\
    ./wait-for-pg.sh db 5432 30 -- \
    uvicorn src.app:app --host 0.0.0.0 --port 8080\
"]