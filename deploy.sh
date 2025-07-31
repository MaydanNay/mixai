cat > deploy.sh << 'EOF'

set -euo pipefail

# Путь к файлу Docker Compose
COMPOSE_FILE="docker/docker-compose.prod.yml"

echo "=== 1. Очистка Docker: образы, контейнеры, тома и кэш билдера ==="
docker system prune -a --volumes -f
docker builder prune -f

echo
    echo "=== 2. Переходим в папку проекта и обновляем код ==="
git pull origin main

echo
    echo "=== 3. Обновление образов внешних сервисов ==="
docker compose -f "$COMPOSE_FILE" pull \
    db \
    qdrant

echo
    echo "=== 4. Сборка и запуск приложения через Docker Compose ==="
docker compose -f "$COMPOSE_FILE" up -d --build --force-recreate --remove-orphans

echo
    echo "=== 5. Ожидание готовности PostgreSQL ==="
until docker exec mxr_postgres pg_isready -U maydan > /dev/null 2>&1; do
    echo "Ожидаем PostgreSQL..."
    sleep 2

done

echo
    echo "=== 6. Просмотр логов приложения ==="
docker compose -f "$COMPOSE_FILE" logs -f
EOF
