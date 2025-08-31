#!/bin/bash
set -eu

BACKEND_URL="${BACKEND_BASE_URL:-http://app:8080}/health"
TIMEOUT=${WAIT_TIMEOUT:-60}
END=$(( $(date +%s) + TIMEOUT ))
READY=0

while [ "$(date +%s)" -lt "$END" ]; do
    if curl -fsS "$BACKEND_URL" >/dev/null 2>&1; then
        echo "backend ready"
        READY=1
        break
    fi
    echo "waiting for backend..."
    sleep 1
done

# Чиним права для wa_session
if [ -d /app/wa_session ]; then
    chown -R node:node /app/wa_session
fi

if [ "$READY" -ne 1 ]; then
    echo "wait timeout reached after ${TIMEOUT}s, starting anyway"
fi

# Запускаем от имени node
exec su-exec node node whatsapp.js
