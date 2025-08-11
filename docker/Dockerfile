FROM python:3.13-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive

WORKDIR /app

# Системные зависимости (объединены)
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    chromium-driver \
    fonts-liberation \
    libnss3 \
    libxss1 \
    libatk-bridge2.0-0 \
    libgtk-3-0 \
    postgresql-client \
    build-essential \
    python3-dev \
    gcc \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    libjpeg-dev \
    zlib1g-dev \
    libmagic1 \
    poppler-utils \        # pdftotext
    tesseract-ocr \        # OCR (опционально)
    antiword \             # .doc
    unrtf \                # .rtf
    catdoc \               # .doc
    odt2txt \              # .odt
    libreoffice-writer \   # опция: убрать если не нужна конвертация .doc -> .docx
    && rm -rf /var/lib/apt/lists/*

# Копируем зависимости и скрипт ожидания БД
COPY requirements.txt wait-for-pg.sh ./

RUN chmod +x wait-for-pg.sh \
    && python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && mkdir -p .uploads/business .uploads/manager .download

# Копируем исходники
COPY src/ src/

EXPOSE 8080

CMD ["bash","-lc","./wait-for-pg.sh db 5432 30 -- uvicorn src.app:app --host 0.0.0.0 --port 8080"]
